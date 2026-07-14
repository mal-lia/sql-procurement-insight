"""
transform.py
============
TRANSFORM layer — mirrors JD scope "Data Wrangling":
  - Pengumpulan, pembersihan (cleaning), dan transformasi data (Python & SQL)
  - Transformasi dan agregasi data menjadi format yang dapat dianalisis
  - Dokumentasi sumber data, struktur, dan proses pembersihan/transformasi

Steps:
  1. Load raw CSV
  2. Standardize column names
  3. Clean text fields (casing, whitespace)
  4. Parse messy multi-format dates
  5. Strip currency symbols / parse numeric fields
  6. Fix logical errors (negative qty, delivery before PO date, total mismatch)
  7. Drop exact + near duplicates
  8. Handle missing values with explicit, documented rules
  9. Feature engineer columns needed for analysis (lead time, month, etc.)
  10. Save cleaned dataset + a transform log (data quality report)
"""

import re
import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "procurement_transactions_raw.csv"
CLEAN_PATH = ROOT / "data" / "processed" / "procurement_transactions_clean.csv"
LOG_PATH = ROOT / "reports" / "data_quality_report.md"

DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%m-%d-%Y", "%d %b %Y"]


def parse_messy_date(value):
    if pd.isna(value) or str(value).strip() in {"", "N/A", "-"}:
        return pd.NaT
    value = str(value).strip()
    for fmt in DATE_FORMATS:
        try:
            return pd.to_datetime(value, format=fmt)
        except ValueError:
            continue
    return pd.to_datetime(value, errors="coerce")  # last-resort fallback


def parse_messy_price(value):
    if pd.isna(value) or str(value).strip() == "":
        return np.nan
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value)
    s = re.sub(r"[^0-9,.\-]", "", s)   # drop 'Rp', 'IDR', spaces
    s = s.replace(".", "").replace(",", "")  # remove thousand separators
    try:
        return float(s)
    except ValueError:
        return np.nan


def clean_text(series):
    return (
        series.astype(str)
        .str.strip()
        .str.replace(r"\s+", " ", regex=True)
        .replace({"nan": np.nan, "None": np.nan})
    )


def main():
    log = []
    df = pd.read_csv(RAW_PATH)
    log.append(f"Raw rows loaded: {len(df):,}")

    # 1. standardize column names -> snake_case
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]

    # 2. clean text/categorical columns
    text_cols = ["vendor_name", "vendor_category", "item_category",
                 "region", "buyer_name", "payment_status", "approval_status"]
    for col in text_cols:
        df[col] = clean_text(df[col])

    df["vendor_name"] = df["vendor_name"].str.upper().str.replace(r"^PT\.?\s*", "PT ", regex=True)
    df["region"] = df["region"].str.title()
    df["payment_status"] = df["payment_status"].str.strip().str.title().replace(
        {"Partial Paid": "Partially Paid"}
    )
    df["approval_status"] = df["approval_status"].str.title().replace(
        {"Pending Review": "Pending Review"}
    )

    # 3. parse dates
    df["po_date"] = df["po_date"].apply(parse_messy_date)
    df["delivery_date"] = df["delivery_date"].apply(parse_messy_date)

    # 4. parse numeric fields (strip currency symbols, thousand separators)
    df["unit_price"] = df["unit_price"].apply(parse_messy_price)
    df["total_amount_raw"] = df["total_amount"].apply(parse_messy_price)
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")

    # 5. fix logical errors
    n_negative_qty = (df["quantity"] < 0).sum()
    df["quantity"] = df["quantity"].abs()
    log.append(f"Fixed negative quantities: {n_negative_qty} rows (converted to absolute value)")

    n_bad_delivery = (df["delivery_date"] < df["po_date"]).sum()
    df.loc[df["delivery_date"] < df["po_date"], "delivery_date"] = pd.NaT
    log.append(f"Nulled delivery_date earlier than po_date: {n_bad_delivery} rows")

    # recompute total_amount from quantity * unit_price (source of truth),
    # instead of trusting the raw total_amount export which contains injected errors
    df["total_amount"] = df["quantity"] * df["unit_price"]
    mismatch = (
        (df["total_amount_raw"].notna())
        & ((df["total_amount_raw"] - df["total_amount"]).abs() > 1)
    ).sum()
    log.append(f"Recalculated total_amount = quantity * unit_price for all rows "
               f"({mismatch} rows had a mismatching raw total_amount, discarded)")
    df = df.drop(columns=["total_amount_raw"])

    # 6. drop exact duplicates
    before = len(df)
    df = df.drop_duplicates()
    log.append(f"Dropped exact duplicate rows: {before - len(df)}")

    # 7. drop near-duplicates: same PO_ID appearing more than once
    #    (keep the first occurrence, since PO_ID should be a unique business key)
    before = len(df)
    df = df.sort_values("po_date").drop_duplicates(subset="po_id", keep="first")
    log.append(f"Dropped near-duplicate PO_IDs (same PO_ID, different row): {before - len(df)}")

    # 8. handle missing values (documented rules)
    missing_before = df.isna().sum()

    df["region"] = df["region"].fillna("Unknown")
    df["buyer_name"] = df["buyer_name"].fillna("Unassigned")
    df["notes"] = df["notes"].fillna("")
    df["currency"] = df["currency"].str.upper().replace({"RP": "IDR"}).fillna("IDR")

    # rows with missing quantity or unit_price cannot be trusted for revenue
    # analysis -> drop them, but log how many
    before = len(df)
    df = df.dropna(subset=["quantity", "unit_price", "po_date"])
    log.append(f"Dropped rows with missing quantity/unit_price/po_date "
               f"(cannot compute financial value): {before - len(df)}")

    missing_after = df.isna().sum()
    log.append("\nMissing values BEFORE cleanup:\n" + missing_before.to_string())
    log.append("\nMissing values AFTER cleanup:\n" + missing_after.to_string())

    # 9. feature engineering
    df["quantity"] = df["quantity"].astype(int)
    df["lead_time_days"] = (df["delivery_date"] - df["po_date"]).dt.days
    df["po_month"] = df["po_date"].dt.to_period("M").astype(str)
    df["po_year"] = df["po_date"].dt.year

    def bucket(v):
        if v < 1_000_000:
            return "Micro (<1jt)"
        elif v < 10_000_000:
            return "Small (1-10jt)"
        elif v < 100_000_000:
            return "Medium (10-100jt)"
        return "Large (>100jt)"

    df["po_value_bucket"] = df["total_amount"].apply(bucket)

    df = df.reset_index(drop=True)
    log.append(f"\nFinal clean rows: {len(df):,}")
    log.append(f"Final columns: {list(df.columns)}")

    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CLEAN_PATH, index=False)

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "w") as f:
        f.write("# Data Quality / Transform Report\n\n")
        f.write("Auto-generated by `src/transform.py`\n\n```\n")
        f.write("\n".join(log))
        f.write("\n```\n")

    print(f"[transform] wrote {len(df):,} clean rows -> {CLEAN_PATH}")
    print(f"[transform] data quality report -> {LOG_PATH}")


if __name__ == "__main__":
    main()
