# sql-procurement-insight
A data engineering portfolio showcasing data cleansing, pipeline processing, and exploratory analysis of B2B procurement datasets. Data analysis of corporate procurement transactions using Advanced SQL (CTEs, Window Functions) to extract strategic vendor insights and spending patterns. 

# **Data Engineer Portfolio**
A small end-to-end **Extract → Transform → Load → Analyze → Report** pipeline built to
mirror the scope of work in a real Data Engineer Intern job posting
(Strategic Procurement Group, PT Bank Mandiri (Persero) Tbk.):

- ✅ Data Wrangling (collection, cleaning, transformation) with **Python & SQL**
- ✅ Aggregation into analysis-ready format
- ✅ Documentation of data source, structure, and cleaning process
- ✅ Descriptive analysis (mean, median, distribution, frequency) & trend identification
- ✅ Weekly-style summary report
- ✅ Interactive dashboard (Tableau/Power BI) built on top of the SQL layer

---

## Pipeline Diagram

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐     ┌─────────────┐     ┌──────────────┐
│   EXTRACT   │ --> │  TRANSFORM   │ --> │    LOAD     │ --> │   ANALYZE   │ --> │    REPORT    │
│ extract.py  │     │ transform.py │     │   load.py   │     │ analyze.py  │     │ Tableau/PBI  │
│             │     │              │     │             │     │             │     │  + Markdown  │
│ raw messy   │     │ clean dates, │     │ SQLite DB   │     │ SQL business│     │  dashboard   │
│ CSV export  │     │ dedupe, fix  │     │ table:      │     │ questions + │     │  screenshots │
│ (simulated  │     │ types, fill  │     │ purchase_   │     │ descriptive │     │  in README   │
│ ERP export) │     │ missing vals │     │ orders      │     │ stats+charts│     │              │
└─────────────┘     └──────────────┘     └─────────────┘     └─────────────┘     └──────────────┘
      │                     │                    │                   │
      ▼                     ▼                    ▼                   ▼
 data/raw/           data/processed/      data/database/       reports/
```

Run the whole thing end-to-end with:

```bash
pip install -r requirements.txt
python run_pipeline.py
```

---

## Folder Structure

```
mini-procurement-de-pipeline/
├── data/
│   ├── raw/                          # extract.py output — raw, messy CSV
│   │   └── procurement_transactions_raw.csv
│   ├── processed/                    # transform.py output — clean, analysis-ready CSV
│   │   └── procurement_transactions_clean.csv
│   └── database/                     # load.py output — SQLite database
│       └── procurement.db
├── src/
│   ├── extract.py                    # E: generates/simulates raw PO export
│   ├── transform.py                  # T: cleaning, dedup, type-fixing, aggregation
│   ├── load.py                       # L: loads clean data into SQLite
│   └── analyze.py                    # A: descriptive stats, trend, charts
├── sql/
│   └── business_queries.sql          # GROUP BY / window functions / CTEs
├── reports/
│   ├── data_quality_report.md        # auto-generated transform log
│   ├── summary_report.md             # auto-generated descriptive stats + trend
│   └── figures/                      # chart PNGs (dashboard proxy for README)
├── run_pipeline.py                   # orchestrates E -> T -> L -> A
├── requirements.txt
└── README.md
```

---

## Data Dictionary

**Raw file** (`data/raw/procurement_transactions_raw.csv`) — intentionally messy,
column names in Title Case with spaces, mixed types.

**Clean file** (`data/processed/procurement_transactions_clean.csv`) — one row per
Purchase Order, snake_case columns:

| Column | Type | Description |
|---|---|---|
| `po_id` | string | Unique Purchase Order ID (business key), format `PO-20240xx` |
| `vendor_name` | string | Vendor/supplier name, standardized casing (`PT ...`) |
| `vendor_category` | string | Vendor category: Office Supplies, IT Equipment, Consulting Services, Raw Materials, Logistics, Maintenance & Repair |
| `item_category` | string | Specific item/service purchased |
| `po_date` | date | Date the PO was raised (parsed from 4 different raw date formats) |
| `delivery_date` | date | Date goods/services delivered; nulled if earlier than `po_date` (data error) |
| `quantity` | int | Quantity ordered (raw negative values corrected to absolute) |
| `unit_price` | float | Price per unit in IDR (currency symbols/separators stripped) |
| `total_amount` | float | **Recalculated** as `quantity * unit_price` (source of truth — raw totals in the export contained injected errors and are discarded) |
| `currency` | string | Standardized to `IDR` / `USD` |
| `payment_status` | string | Paid / Pending / Overdue / Partially Paid |
| `region` | string | Delivery region; missing values filled as `Unknown` |
| `buyer_name` | string | Internal buyer/PIC; missing filled as `Unassigned` |
| `approval_status` | string | Approved / Rejected / Pending Review |
| `notes` | string | Free-text notes; missing filled as empty string |
| `lead_time_days` | int | Engineered: `delivery_date - po_date` in days |
| `po_month` | string | Engineered: `YYYY-MM`, used for monthly trend analysis |
| `po_year` | int | Engineered: year of `po_date` |
| `po_value_bucket` | string | Engineered: Micro / Small / Medium / Large PO value segment |

---

## Cleaning & Transformation Rules (Documentation)

Full auto-generated log lives in [`reports/data_quality_report.md`](reports/data_quality_report.md).
Summary of the rules applied in `src/transform.py`:

1. **Column names** → standardized to snake_case.
2. **Text fields** → trimmed whitespace, collapsed multiple spaces, standardized casing (vendor names uppercase, regions title case, statuses title case).
3. **Dates** → parsed from 4 mixed raw formats (`%Y-%m-%d`, `%d/%m/%Y`, `%m-%d-%Y`, `%d %b %Y`) into a single `datetime` type.
4. **Currency fields** → stripped `Rp`, `IDR`, thousand separators, and cast to float.
5. **Negative quantities** → converted to absolute value (data entry error, not a return/refund flag in this dataset).
6. **Delivery before PO date** → treated as a logic error; `delivery_date` set to null rather than kept invalid.
7. **`total_amount`** → **recomputed** from `quantity * unit_price` rather than trusting the raw field, since raw totals contained injected mismatches.
8. **Duplicates** → exact duplicate rows dropped; then near-duplicate `po_id` (same business key, e.g. re-exported/re-entered rows) deduplicated, keeping the first occurrence.
9. **Missing values** → explicit rules per column (see data dictionary); rows missing `quantity`, `unit_price`, or `po_date` are dropped since financial value can't be computed or trusted.

---

## SQL Business Questions (`sql/business_queries.sql`)

Beyond `SELECT *`, the query file answers real procurement questions using
`GROUP BY`, window functions (`RANK`, `LAG`, `SUM() OVER`), and CTEs:

1. Top 10 vendors by spend + % share of total spend
2. Monthly spend trend per vendor category with month-over-month change (`LAG`)
3. Top-3 vendor ranking within each category (`RANK() OVER (PARTITION BY ...)`)
4. Payment status breakdown (how much money is stuck in Overdue/Pending)
5. Average delivery lead time by category
6. Vendor concentration risk / Pareto (80-20) analysis via cumulative spend %
7. PO value distribution by bucket
8. Region-level spend ranking per year

Run them directly against the SQLite DB:

```bash
sqlite3 data/database/procurement.db < sql/business_queries.sql
```

---

## Descriptive Analysis & Trends (`src/analyze.py`)

Generates `reports/summary_report.md` and 5 charts in `reports/figures/`:

| Chart | What it shows |
|---|---|
| `01_po_count_by_category.png` | Frequency of POs per vendor category |
| `02_monthly_spend_trend.png` | Monthly total spend trend |
| `03_po_value_distribution.png` | Distribution of PO value buckets (Micro/Small/Medium/Large) |
| `04_top10_vendor_spend.png` | Top 10 vendors by total spend |
| `05_lead_time_distribution.png` | Distribution of delivery lead time (days) |

---

## Dashboard (Tableau Public)
Interactive Dashboard (Tableau Public) To provide interactive visualizations for management (Executive-ready View), budget absorption data processed at the SQL level is presented in an interactive dashboard. 👉 Check It Out! [Dashboard [Strategic Procurement Overview Dashboard.twb]

**Preview Components & Business Analysis (Procurement Perspective)**
* **Dashboard ComponentsChart TypesKey Business Functions & MetricsExecutive KPIs** [Text Cards] Monitor overall transaction volume (2,780 POs), total budget commitment (47.3T IDR), and the efficiency of delivery lead times (12.75 days).
* **Month-over-Month Trend** [Line Chart (Dual Axis)] Identify trends in monthly spending fluctuations and detect anomalies or spikes in operational expenses over time.
* **Spend by Category** [Horizontal Bar Chart] Analyze the largest budget allocations by vendor category to determine the areas with the highest spending (e.g., IT Equipment).
* **Top 10 Vendor Dependency** [TreemapMap] Supplier Concentration Risk (Pareto Analysis) to monitor which vendors control the largest share of capital in order to minimize single-vendor dependency.
* **Financial Risk Profile** [Colored Bar Chart] Business Liquidity Alert: Displays the amount of corporate funds currently held in Overdue (Red), Pending, or Paid statuses, color-coded for visual clarity.

---

## How to Run

```bash
git clone <this-repo>
cd mini-procurement-de-pipeline
pip install -r requirements.txt
python run_pipeline.py
```

This regenerates everything: raw data → clean data → SQLite DB → charts → reports.

---

## Why this project

Built as a portfolio piece to demonstrate the exact scope of work listed for a
Data Engineer Intern role at a Strategic Procurement Group: data wrangling with
Python & SQL, aggregation, descriptive analysis, dashboarding, and — the part
most people skip — clear documentation of the data source, structure, and
transformation process.
