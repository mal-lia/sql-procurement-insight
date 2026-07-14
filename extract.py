"""
extract.py
==========
EXTRACT layer of the mini data-engineering pipeline.

Simulates pulling a raw Purchase Order (PO) export from a legacy
procurement/ERP system. Real-world exports like this are almost always
messy: inconsistent date formats, mixed casing, currency symbols baked
into numeric fields, duplicate rows, missing values, and typos in
categorical fields.

Since this is a portfolio project (no live source system / API
credentials), we SYNTHESIZE a raw CSV that mimics those real-world data
quality issues on purpose, so the Transform step has real work to do.

Output: data/raw/procurement_transactions_raw.csv
"""

import random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path

RAW_PATH = Path(__file__).resolve().parents[1] / "data" / "raw" / "procurement_transactions_raw.csv"

random.seed(42)
np.random.seed(42)

N_ROWS = 3000

VENDOR_POOL = [
    "PT Sumber Rejeki Abadi", "cv maju bersama", "PT. Sinar Teknologi Nusantara",
    "  PT Kirana Logistik ", "PT ANUGERAH OFFICE SUPPLIES", "cv karya mandiri",
    "PT Global Consulting Partners", "PT Bangun Konstruksi Jaya", "pt nusantara digital solusi",
    "PT Prima Mekar Sentosa", "CV Tiga Putra", "PT Solusi Data Indonesia",
    "PT Cipta Cargo Ekspres", "PT Meridian Consulting Group", "pt. berkah material sejahtera",
]

VENDOR_CATEGORY = ["Office Supplies", "IT Equipment", "Consulting Services",
                    "Raw Materials", "Logistics", "Maintenance & Repair"]

ITEM_CATEGORY_MAP = {
    "Office Supplies": ["Printer Paper", "Toner Cartridge", "Stationery Set", "Office Furniture"],
    "IT Equipment": ["Laptop", "Server Rack", "Network Switch", "Monitor"],
    "Consulting Services": ["Data Strategy Advisory", "Process Audit", "Training Program"],
    "Raw Materials": ["Steel Sheet", "Cement", "Cabling Wire", "Packaging Material"],
    "Logistics": ["Freight Service", "Warehousing", "Last-mile Delivery"],
    "Maintenance & Repair": ["HVAC Service", "Generator Maintenance", "IT Support Contract"],
}

REGION_POOL = ["Jabodetabek", "jabodetabek", "Jawa Barat", "JAWA TIMUR", "Jawa Tengah",
               "Sumatera Utara", "Kalimantan Timur", "Sulawesi Selatan", "Bali", None]

BUYER_POOL = ["Andi Wirawan", "Siti Kurniawati", "Budi Santoso", "Dewi Anggraeni",
              "Rizky Pratama", "Nadia Salsabila", "Fajar Nugroho", "Maya Puspita"]

PAYMENT_STATUS_POOL = ["Paid", "paid", "PAID", "Pending", "pending", "Overdue",
                        "overdue ", "Partially Paid", "partial paid"]

APPROVAL_STATUS_POOL = ["Approved", "approved", "Rejected", "Pending Review", "APPROVED"]

DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%m-%d-%Y", "%d %b %Y"]


def random_date(start, end):
    delta = end - start
    return start + timedelta(days=random.randint(0, delta.days))


def format_messy_date(dt, force_missing=False):
    if force_missing:
        return random.choice([None, "", "N/A", "-"])
    fmt = random.choice(DATE_FORMATS)
    return dt.strftime(fmt)


def messy_price(price, force_missing=False):
    if force_missing:
        return random.choice([None, ""])
    style = random.random()
    if style < 0.3:
        return f"Rp {price:,.0f}".replace(",", ".")
    elif style < 0.5:
        return f"IDR{price:,.0f}"
    else:
        return price


def build_rows(n):
    rows = []
    start_date = datetime(2024, 1, 1)
    end_date = datetime(2026, 6, 30)

    for i in range(n):
        po_id = f"PO-{2024000 + i}"
        vendor = random.choice(VENDOR_POOL)
        category = random.choice(VENDOR_CATEGORY)
        item = random.choice(ITEM_CATEGORY_MAP[category])

        po_date = random_date(start_date, end_date)
        # sometimes delivery happens BEFORE po_date (data entry error) on purpose
        delivery_offset = random.choice([-3, 2, 5, 7, 10, 14, 21, 30])
        delivery_date = po_date + timedelta(days=delivery_offset)

        qty = random.randint(1, 500)
        if random.random() < 0.03:
            qty = -qty  # bad data: negative quantity

        unit_price = round(random.uniform(50_000, 25_000_000), -2)
        total_amount = qty * unit_price
        # inject mismatch errors into ~5% of totals
        if random.random() < 0.05:
            total_amount = total_amount * random.choice([0.5, 1.5, 0])

        row = {
            "PO_ID": po_id,
            "Vendor Name": vendor,
            "Vendor Category": category,
            "PO Date": format_messy_date(po_date, force_missing=(random.random() < 0.02)),
            "Delivery Date": format_messy_date(delivery_date, force_missing=(random.random() < 0.08)),
            "Item Category": item,
            "Quantity": qty if random.random() > 0.02 else None,
            "Unit Price": messy_price(unit_price, force_missing=(random.random() < 0.04)),
            "Total Amount": messy_price(total_amount, force_missing=(random.random() < 0.06)),
            "Currency": random.choice(["IDR", "IDR", "IDR", "idr", "Rp", "USD"]),
            "Payment Status": random.choice(PAYMENT_STATUS_POOL),
            "Region": random.choice(REGION_POOL),
            "Buyer Name": random.choice(BUYER_POOL) if random.random() > 0.03 else None,
            "Approval Status": random.choice(APPROVAL_STATUS_POOL),
            "Notes": random.choice([None, "", "urgent po", "revisi harga", "sesuai kontrak tahunan"]),
        }
        rows.append(row)

    return rows


def main():
    rows = build_rows(N_ROWS)
    df = pd.DataFrame(rows)

    # inject exact duplicate rows (simulating double-export / double-entry)
    dup_sample = df.sample(frac=0.03, random_state=1)
    df = pd.concat([df, dup_sample], ignore_index=True)

    # inject near-duplicate PO_IDs with different casing/whitespace in vendor name
    near_dup = df.sample(frac=0.01, random_state=2).copy()
    near_dup["Vendor Name"] = near_dup["Vendor Name"].str.upper()
    df = pd.concat([df, near_dup], ignore_index=True)

    df = df.sample(frac=1, random_state=3).reset_index(drop=True)  # shuffle

    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(RAW_PATH, index=False)
    print(f"[extract] wrote {len(df):,} raw rows -> {RAW_PATH}")


if __name__ == "__main__":
    main()
