"""
analyze.py
==========
ANALYZE layer — mirrors JD scope "Analisa & Pelaporan":
  - Analisis deskriptif (mean, median, distribusi, frekuensi)
  - Identifikasi tren atau pola
  - Membuat laporan mingguan/berkala + visualisasi (dashboard proxy)

Runs the SQL business questions against the SQLite DB, prints descriptive
statistics, and saves chart images into reports/figures/ for the README /
as a stand-in for the Tableau/Power BI dashboard.
"""

import sqlite3
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "database" / "procurement.db"
FIG_DIR = ROOT / "reports" / "figures"
REPORT_PATH = ROOT / "reports" / "summary_report.md"

plt.rcParams["figure.dpi"] = 120
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False
COLOR_PRIMARY = "#003876"   # Bank Mandiri-ish navy
COLOR_ACCENT = "#F9A825"    # gold accent


def main():
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT * FROM purchase_orders", conn, parse_dates=["po_date", "delivery_date"])
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    report_lines = ["# Summary Report — Procurement Purchase Orders\n"]
    report_lines.append(f"Generated from {len(df):,} clean rows.\n")

    # ---------- 1. Descriptive statistics ----------
    desc = df["total_amount"].describe(percentiles=[0.25, 0.5, 0.75, 0.9])
    report_lines.append("## Descriptive statistics — Total Amount (IDR)\n")
    report_lines.append("```\n" + desc.to_string() + "\n```\n")
    report_lines.append(f"- Mean PO value: Rp {df['total_amount'].mean():,.0f}\n")
    report_lines.append(f"- Median PO value: Rp {df['total_amount'].median():,.0f}\n")
    report_lines.append(f"- Std dev: Rp {df['total_amount'].std():,.0f}\n")

    # ---------- 2. Frequency: PO count by category ----------
    freq = df["vendor_category"].value_counts()
    report_lines.append("\n## Frequency — PO count by Vendor Category\n")
    report_lines.append("```\n" + freq.to_string() + "\n```\n")

    fig, ax = plt.subplots(figsize=(7, 4))
    freq.sort_values().plot(kind="barh", ax=ax, color=COLOR_PRIMARY)
    ax.set_title("Jumlah PO per Kategori Vendor")
    ax.set_xlabel("Jumlah PO")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "01_po_count_by_category.png")
    plt.close()

    # ---------- 3. Trend: monthly spend ----------
    monthly = df.groupby("po_month")["total_amount"].sum().sort_index()
    fig, ax = plt.subplots(figsize=(9, 4))
    monthly.plot(ax=ax, color=COLOR_PRIMARY, marker="o", linewidth=2)
    ax.set_title("Tren Total Spend Bulanan")
    ax.set_ylabel("Total Amount (IDR)")
    ax.set_xlabel("Bulan")
    plt.xticks(rotation=60)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "02_monthly_spend_trend.png")
    plt.close()

    # ---------- 4. Distribution: PO value buckets ----------
    bucket_order = ["Micro (<1jt)", "Small (1-10jt)", "Medium (10-100jt)", "Large (>100jt)"]
    bucket_counts = df["po_value_bucket"].value_counts().reindex(bucket_order)
    fig, ax = plt.subplots(figsize=(6, 4))
    bucket_counts.plot(kind="bar", ax=ax, color=COLOR_ACCENT)
    ax.set_title("Distribusi Nilai PO")
    ax.set_ylabel("Jumlah PO")
    plt.xticks(rotation=20)
    plt.tight_layout()
    plt.savefig(FIG_DIR / "03_po_value_distribution.png")
    plt.close()

    # ---------- 5. Top 10 vendor by spend ----------
    top_vendor = df.groupby("vendor_name")["total_amount"].sum().nlargest(10).sort_values()
    fig, ax = plt.subplots(figsize=(8, 5))
    top_vendor.plot(kind="barh", ax=ax, color=COLOR_PRIMARY)
    ax.set_title("Top 10 Vendor by Total Spend")
    ax.set_xlabel("Total Amount (IDR)")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "04_top10_vendor_spend.png")
    plt.close()

    # ---------- 6. Lead time distribution ----------
    fig, ax = plt.subplots(figsize=(7, 4))
    df["lead_time_days"].dropna().plot(kind="hist", bins=20, ax=ax, color=COLOR_PRIMARY, edgecolor="white")
    ax.set_title("Distribusi Lead Time Pengiriman (hari)")
    ax.set_xlabel("Hari")
    plt.tight_layout()
    plt.savefig(FIG_DIR / "05_lead_time_distribution.png")
    plt.close()

    report_lines.append("\n## Charts\n")
    report_lines.append("See `reports/figures/` — "
                         "01 PO count by category, 02 monthly spend trend, "
                         "03 PO value distribution, 04 top 10 vendors, "
                         "05 lead time distribution.\n")

    # ---------- 7. Simple trend signal ----------
    pct_change = monthly.pct_change().dropna()
    trend_direction = "naik" if pct_change.tail(3).mean() > 0 else "turun"
    report_lines.append(f"\n## Trend signal\n")
    report_lines.append(f"Rata-rata perubahan spend 3 bulan terakhir cenderung **{trend_direction}** "
                         f"({pct_change.tail(3).mean()*100:.1f}% MoM rata-rata).\n")

    with open(REPORT_PATH, "w") as f:
        f.write("\n".join(report_lines))

    print(f"[analyze] wrote charts -> {FIG_DIR}")
    print(f"[analyze] wrote summary report -> {REPORT_PATH}")
    conn.close()


if __name__ == "__main__":
    main()
