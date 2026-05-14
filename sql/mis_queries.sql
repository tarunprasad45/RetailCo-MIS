-- RetailCo MIS — Reference SQL Query Library
-- Database: retailco_mis.db (SQLite)
-- Run via: sqlite3 data/retailco_mis.db < sql/mis_queries.sql

-- ─────────────────────────────────────────────────────────────
-- 1. EXECUTIVE: Annual revenue & profit by region
-- ─────────────────────────────────────────────────────────────
SELECT
    year,
    region,
    ROUND(SUM(sales), 0)  AS total_revenue,
    ROUND(SUM(profit), 0) AS total_profit,
    ROUND(SUM(profit) * 100.0 / SUM(sales), 2) AS margin_pct,
    COUNT(DISTINCT order_id) AS total_orders
FROM fact_orders
GROUP BY year, region
ORDER BY year, total_revenue DESC;

-- ─────────────────────────────────────────────────────────────
-- 2. SALES: Top 10 products by revenue (all time)
-- ─────────────────────────────────────────────────────────────
SELECT
    product_name,
    category,
    sub_category,
    ROUND(SUM(sales), 0)    AS total_revenue,
    ROUND(SUM(profit), 0)   AS total_profit,
    SUM(quantity)           AS units_sold,
    COUNT(DISTINCT order_id) AS order_count
FROM fact_orders
GROUP BY product_id
ORDER BY total_revenue DESC
LIMIT 10;

-- ─────────────────────────────────────────────────────────────
-- 3. VARIANCE: Months where ALL regions missed target
-- ─────────────────────────────────────────────────────────────
SELECT year_month, COUNT(*) AS regions_missing
FROM sales_targets
WHERE status = 'Below Target'
GROUP BY year_month
HAVING regions_missing >= 3
ORDER BY year_month;

-- ─────────────────────────────────────────────────────────────
-- 4. EMPLOYEE: Top performer per region (lifetime revenue)
-- ─────────────────────────────────────────────────────────────
SELECT
    region,
    employee_name,
    ROUND(SUM(revenue_generated), 0) AS lifetime_revenue,
    ROUND(AVG(productivity_score), 1) AS avg_productivity,
    ROUND(AVG(attendance_pct), 1)    AS avg_attendance
FROM employee_performance
GROUP BY region, employee_id
QUALIFY ROW_NUMBER() OVER (PARTITION BY region ORDER BY SUM(revenue_generated) DESC) = 1;

-- ─────────────────────────────────────────────────────────────
-- 5. OPERATIONS: Most over-budget departments (all time avg)
-- ─────────────────────────────────────────────────────────────
SELECT
    department,
    ROUND(AVG(budget_variance_pct), 2) AS avg_variance_pct,
    SUM(over_budget_flag)              AS months_over_budget,
    ROUND(SUM(budget_variance_abs), 0) AS total_overspend
FROM mis_operations
GROUP BY department
ORDER BY avg_variance_pct DESC;

-- ─────────────────────────────────────────────────────────────
-- 6. INVENTORY: Loss-making sub-categories
-- ─────────────────────────────────────────────────────────────
SELECT
    sub_category,
    COUNT(*) AS products,
    ROUND(SUM(total_revenue), 0)  AS revenue,
    ROUND(SUM(total_profit), 0)   AS profit,
    ROUND(AVG(margin_pct), 2)     AS avg_margin_pct
FROM mis_inventory_proxy
WHERE margin_flag = 'Loss Making'
GROUP BY sub_category
ORDER BY profit ASC;

-- ─────────────────────────────────────────────────────────────
-- 7. ALERTS: Count by type and severity
-- ─────────────────────────────────────────────────────────────
SELECT
    alert_type,
    severity,
    COUNT(*) AS alert_count
FROM mis_exception_alerts
GROUP BY alert_type, severity
ORDER BY
    CASE severity WHEN 'Critical' THEN 1 WHEN 'High' THEN 2 WHEN 'Medium' THEN 3 ELSE 4 END,
    alert_count DESC;

-- ─────────────────────────────────────────────────────────────
-- 8. FORECAST: Next 3 months vs recent actuals
-- ─────────────────────────────────────────────────────────────
SELECT
    year_month, region, category,
    ROUND(total_sales, 0)     AS actual_sales,
    ROUND(sma3_forecast, 0)   AS forecast_sales,
    row_type
FROM mis_forecast
WHERE year_month >= '2017-07'
ORDER BY year_month, region, category;
