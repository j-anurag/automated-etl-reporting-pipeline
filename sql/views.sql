-- ============================================================
-- Reporting Views — SQL Analytics Pipeline
-- ============================================================

-- ------------------------------------------------------------
-- vw_monthly_revenue: revenue + orders + customers per month
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW vw_monthly_revenue AS
SELECT
    d.year,
    d.month,
    d.month_label                                   AS period,
    d.month_name,
    COUNT(DISTINCT t.invoice_id)                    AS total_orders,
    COUNT(DISTINCT t.customer_id)                   AS unique_customers,
    COUNT(*)                                        AS line_items,
    SUM(CASE WHEN NOT t.is_return THEN t.net_revenue ELSE 0 END) AS gross_sales,
    SUM(CASE WHEN t.is_return THEN ABS(t.net_revenue) ELSE 0 END) AS total_returns,
    SUM(t.net_revenue)                              AS net_revenue,
    SUM(t.discount_amount)                          AS total_discounts,
    ROUND(AVG(CASE WHEN NOT t.is_return
              THEN t.net_revenue / NULLIF(t.quantity, 0) END), 2) AS avg_unit_price,
    COUNT(CASE WHEN t.is_return THEN 1 END)         AS return_line_items
FROM fact_transactions t
JOIN dim_date d ON d.date_id = t.date_id
GROUP BY d.year, d.month, d.month_label, d.month_name
ORDER BY d.year, d.month;

-- ------------------------------------------------------------
-- vw_product_performance: top products by revenue
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW vw_product_performance AS
SELECT
    p.product_code,
    p.product_name,
    p.category,
    p.sub_category,
    COUNT(DISTINCT t.invoice_id)    AS total_orders,
    SUM(CASE WHEN NOT t.is_return THEN t.quantity ELSE 0 END)       AS units_sold,
    SUM(CASE WHEN NOT t.is_return THEN t.net_revenue ELSE 0 END)    AS gross_sales,
    SUM(CASE WHEN t.is_return THEN ABS(t.net_revenue) ELSE 0 END)   AS returns_value,
    SUM(t.net_revenue)              AS net_revenue,
    ROUND(AVG(t.discount_pct), 2)  AS avg_discount_pct,
    ROUND(
        SUM(CASE WHEN t.is_return THEN 1 ELSE 0 END)::NUMERIC
        / NULLIF(COUNT(*), 0) * 100, 2
    )                               AS return_rate_pct
FROM fact_transactions t
JOIN dim_product p ON p.product_id = t.product_id
GROUP BY p.product_id, p.product_code, p.product_name, p.category, p.sub_category;

-- ------------------------------------------------------------
-- vw_regional_performance: region × category breakdown
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW vw_regional_performance AS
SELECT
    c.region,
    p.category,
    d.year,
    d.quarter,
    d.quarter_label,
    COUNT(DISTINCT t.invoice_id)    AS total_orders,
    COUNT(DISTINCT t.customer_id)   AS unique_customers,
    SUM(t.net_revenue)              AS net_revenue,
    ROUND(AVG(t.net_revenue), 2)    AS avg_order_line_value
FROM fact_transactions t
JOIN dim_date d      ON d.date_id     = t.date_id
JOIN dim_product p   ON p.product_id  = t.product_id
JOIN dim_customer c  ON c.customer_id = t.customer_id
GROUP BY c.region, p.category, d.year, d.quarter, d.quarter_label;

-- ------------------------------------------------------------
-- vw_customer_segments: segment KPI summary
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW vw_customer_segments AS
SELECT
    c.segment,
    c.region,
    COUNT(DISTINCT c.customer_id)   AS total_customers,
    COUNT(DISTINCT t.invoice_id)    AS total_orders,
    SUM(t.net_revenue)              AS net_revenue,
    ROUND(SUM(t.net_revenue)
          / NULLIF(COUNT(DISTINCT c.customer_id), 0), 2) AS revenue_per_customer,
    ROUND(SUM(t.net_revenue)
          / NULLIF(COUNT(DISTINCT t.invoice_id), 0), 2)  AS avg_order_value,
    ROUND(AVG(t.discount_pct), 2)   AS avg_discount_pct
FROM fact_transactions t
JOIN dim_customer c ON c.customer_id = t.customer_id
WHERE NOT t.is_return
GROUP BY c.segment, c.region;

-- ------------------------------------------------------------
-- vw_exec_summary: single-row executive KPIs
-- ------------------------------------------------------------
CREATE OR REPLACE VIEW vw_exec_summary AS
WITH base AS (
    SELECT
        SUM(CASE WHEN NOT is_return THEN net_revenue ELSE 0 END) AS total_gross_sales,
        SUM(net_revenue)                                          AS total_net_revenue,
        SUM(CASE WHEN is_return THEN ABS(net_revenue) ELSE 0 END)AS total_returns,
        COUNT(DISTINCT invoice_id)                                AS total_orders,
        COUNT(DISTINCT customer_id)                               AS total_customers,
        SUM(discount_amount)                                      AS total_discounts,
        COUNT(CASE WHEN is_return THEN 1 END)                     AS return_count,
        COUNT(*)                                                  AS total_line_items
    FROM fact_transactions
),
order_values AS (
    SELECT invoice_id, SUM(net_revenue) AS order_total
    FROM fact_transactions
    WHERE NOT is_return
    GROUP BY invoice_id
)
SELECT
    b.total_gross_sales,
    b.total_net_revenue,
    b.total_returns,
    b.total_orders,
    b.total_customers,
    b.total_discounts,
    b.return_count,
    b.total_line_items,
    ROUND(b.total_returns / NULLIF(b.total_gross_sales, 0) * 100, 2) AS return_rate_pct,
    ROUND(b.total_discounts / NULLIF(b.total_gross_sales, 0) * 100, 2) AS discount_rate_pct,
    ROUND(AVG(ov.order_total), 2)                                     AS avg_order_value,
    ROUND(b.total_net_revenue / NULLIF(b.total_customers, 0), 2)      AS revenue_per_customer
FROM base b, order_values ov
GROUP BY b.total_gross_sales, b.total_net_revenue, b.total_returns,
         b.total_orders, b.total_customers, b.total_discounts,
         b.return_count, b.total_line_items;
