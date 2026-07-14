"""
load.py
=======
LOAD layer — writes the cleaned dataset into a SQLite database so it can be
queried with SQL (GROUP BY, window functions, CTEs) and connected to a BI
tool (Tableau Public / Power BI) for dashboarding.

Output: data/database/procurement.db  (table: purchase_orders)
"""

import sqlite3
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLEAN_PATH = ROOT / "data" / "processed" / "procurement_transactions_clean.csv"
DB_PATH = ROOT / "data" / "database" / "procurement.db"


def main():
    df = pd.read_csv(CLEAN_PATH, parse_dates=["po_date", "delivery_date"])

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    df.to_sql("purchase_orders", conn, if_exists="replace", index=False)

    conn.execute("CREATE INDEX IF NOT EXISTS idx_po_date ON purchase_orders(po_date)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_vendor ON purchase_orders(vendor_name)")
    conn.commit()

    n = conn.execute("SELECT COUNT(*) FROM purchase_orders").fetchone()[0]
    print(f"[load] loaded {n:,} rows into {DB_PATH} (table: purchase_orders)")
    conn.close()


if __name__ == "__main__":
    main()
