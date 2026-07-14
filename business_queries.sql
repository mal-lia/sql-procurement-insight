-- ============================================================
-- business_queries.sql
-- Table: purchase_orders (SQLite, data/database/procurement.db)
-- These answer real procurement/vendor-management business questions,
-- not just SELECT * — includes GROUP BY, window functions, and CTEs.
-- ============================================================


-- 1) Top 10 vendors by total spend, with each vendor's share of total spend
--    (window function: SUM() OVER ())
SELECT
    vendor_name,
    ROUND(SUM(total_amount), 0)                              AS total_spend,
    COUNT(*)                                                  AS total_po,
    ROUND(SUM(total_amount) * 100.0 /
          SUM(SUM(total_amount)) OVER (), 2)                  AS pct_of_total_spend
FROM purchase_orders
GROUP BY vendor_name
ORDER BY total_spend DESC
LIMIT 10;


-- 2) Monthly spend trend per vendor category, plus month-over-month change
--    (CTE + window function LAG)
WITH monthly_spend AS (
    SELECT
        po_month,
        vendor_category,
        SUM(total_amount) AS spend
    FROM purchase_orders
    GROUP BY po_month, vendor_category
)
SELECT
    po_month,
    vendor_category,
    spend,
    ROUND(spend - LAG(spend) OVER (
        PARTITION BY vendor_category ORDER BY po_month
    ), 0) AS mom_change
FROM monthly_spend
ORDER BY vendor_category, po_month;


-- 3) Rank vendors within each category by spend (window function RANK)
WITH vendor_category_spend AS (
    SELECT
        vendor_category,
        vendor_name,
        SUM(total_amount) AS spend
    FROM purchase_orders
    GROUP BY vendor_category, vendor_name
)
SELECT
    vendor_category,
    vendor_name,
    spend,
    RANK() OVER (PARTITION BY vendor_category ORDER BY spend DESC) AS rank_in_category
FROM vendor_category_spend
QUALIFY rank_in_category <= 3
ORDER BY vendor_category, rank_in_category;
-- Note: SQLite < 3.25 doesn't support QUALIFY; if it errors, wrap in a
-- subquery + WHERE rank_in_category <= 3 instead (see query 3b).

-- 3b) Same result, portable version without QUALIFY
SELECT * FROM (
    SELECT
        vendor_category,
        vendor_name,
        spend,
        RANK() OVER (PARTITION BY vendor_category ORDER BY spend DESC) AS rank_in_category
    FROM (
        SELECT vendor_category, vendor_name, SUM(total_amount) AS spend
        FROM purchase_orders
        GROUP BY vendor_category, vendor_name
    )
) WHERE rank_in_category <= 3
ORDER BY vendor_category, rank_in_category;


-- 4) Payment status breakdown — how much money is stuck in Overdue/Pending
SELECT
    payment_status,
    COUNT(*)                                   AS n_po,
    ROUND(SUM(total_amount), 0)                AS total_value,
    ROUND(AVG(total_amount), 0)                AS avg_po_value
FROM purchase_orders
GROUP BY payment_status
ORDER BY total_value DESC;


-- 5) Average delivery lead time by vendor category, with distribution stats
SELECT
    vendor_category,
    COUNT(*)                                       AS n_po,
    ROUND(AVG(lead_time_days), 1)                  AS avg_lead_time,
    MIN(lead_time_days)                             AS min_lead_time,
    MAX(lead_time_days)                             AS max_lead_time
FROM purchase_orders
WHERE lead_time_days IS NOT NULL
GROUP BY vendor_category
ORDER BY avg_lead_time DESC;


-- 6) Vendor concentration risk: cumulative spend % to find how many vendors
--    make up 80% of total spend (Pareto / "80-20" analysis using a CTE + window fn)
WITH vendor_spend AS (
    SELECT vendor_name, SUM(total_amount) AS spend
    FROM purchase_orders
    GROUP BY vendor_name
),
ranked AS (
    SELECT
        vendor_name,
        spend,
        SUM(spend) OVER (ORDER BY spend DESC) AS running_total,
        SUM(spend) OVER ()                     AS grand_total
    FROM vendor_spend
)
SELECT
    vendor_name,
    spend,
    ROUND(running_total * 100.0 / grand_total, 1) AS cumulative_pct
FROM ranked
ORDER BY spend DESC;


-- 7) Purchase order value distribution by bucket (frequency table)
SELECT
    po_value_bucket,
    COUNT(*)                     AS n_po,
    ROUND(SUM(total_amount), 0)  AS total_value
FROM purchase_orders
GROUP BY po_value_bucket
ORDER BY total_value DESC;


-- 8) Region-level spend with running rank per year (CTE + window function)
WITH region_year_spend AS (
    SELECT po_year, region, SUM(total_amount) AS spend
    FROM purchase_orders
    GROUP BY po_year, region
)
SELECT
    po_year,
    region,
    spend,
    RANK() OVER (PARTITION BY po_year ORDER BY spend DESC) AS region_rank
FROM region_year_spend
ORDER BY po_year, region_rank;
