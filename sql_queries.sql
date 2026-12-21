-- E-commerce sales analysis: SQL version of the key questions in analysis.py
-- Assumes a table `orders` loaded from data/ecommerce_orders.csv
-- (standard SQL; works in PostgreSQL / MySQL / SQLite with minor tweaks)

-- 1. Headline KPIs
SELECT COUNT(*)                                   AS total_orders,
       COUNT(DISTINCT customer_id)                AS unique_customers,
       SUM(CASE WHEN NOT returned THEN revenue_inr END) AS total_revenue,
       AVG(CASE WHEN NOT returned THEN revenue_inr END) AS avg_order_value,
       AVG(CASE WHEN returned THEN 1.0 ELSE 0 END) * 100 AS return_rate_pct
FROM orders;

-- 2. Revenue, profit and return rate by category
SELECT category,
       COUNT(*) AS orders,
       SUM(revenue_inr) AS revenue,
       SUM(profit_inr) AS profit,
       ROUND(SUM(profit_inr) * 100.0 / NULLIF(SUM(revenue_inr), 0), 1) AS margin_pct,
       ROUND(AVG(CASE WHEN returned THEN 1.0 ELSE 0 END) * 100, 1) AS return_rate_pct
FROM orders
GROUP BY category
ORDER BY revenue DESC;

-- 3. Monthly revenue trend with month-on-month growth (window function)
WITH monthly AS (
    SELECT DATE_TRUNC('month', order_date) AS month,
           SUM(revenue_inr) AS revenue
    FROM orders
    WHERE NOT returned
    GROUP BY 1
)
SELECT month, revenue,
       LAG(revenue) OVER (ORDER BY month) AS prev_month_revenue,
       ROUND((revenue - LAG(revenue) OVER (ORDER BY month)) * 100.0
             / LAG(revenue) OVER (ORDER BY month), 1) AS mom_growth_pct
FROM monthly
ORDER BY month;

-- 4. Top 10 cities by revenue
SELECT city, COUNT(*) AS orders, SUM(revenue_inr) AS revenue
FROM orders
WHERE NOT returned
GROUP BY city
ORDER BY revenue DESC
LIMIT 10;

-- 5. Does heavy discounting destroy margin?
SELECT CASE WHEN discount_pct = 0 THEN '0%'
            WHEN discount_pct <= 10 THEN '1-10%'
            WHEN discount_pct <= 20 THEN '11-20%'
            WHEN discount_pct <= 30 THEN '21-30%'
            ELSE '30%+' END AS discount_band,
       COUNT(*) AS orders,
       SUM(revenue_inr) AS revenue,
       ROUND(SUM(profit_inr) * 100.0 / NULLIF(SUM(revenue_inr), 0), 1) AS margin_pct
FROM orders
GROUP BY discount_band
ORDER BY MIN(discount_pct);

-- 6. Repeat vs one-time customers (CTE + CASE segmentation)
WITH customer_orders AS (
    SELECT customer_id, COUNT(*) AS orders, SUM(revenue_inr) AS lifetime_value
    FROM orders
    WHERE NOT returned
    GROUP BY customer_id
)
SELECT CASE WHEN orders = 1 THEN 'One-time'
            WHEN orders = 2 THEN 'Repeat (2)'
            WHEN orders <= 4 THEN 'Loyal (3-4)'
            ELSE 'Champion (5+)' END AS segment,
       COUNT(*) AS customers,
       SUM(lifetime_value) AS revenue,
       ROUND(AVG(lifetime_value)) AS avg_customer_value
FROM customer_orders
GROUP BY segment;

-- 7. Payment-method mix by year (UPI growth story)
SELECT EXTRACT(YEAR FROM order_date) AS year,
       payment_method,
       COUNT(*) AS orders,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER
             (PARTITION BY EXTRACT(YEAR FROM order_date)), 1) AS share_pct
FROM orders
GROUP BY year, payment_method
ORDER BY year, share_pct DESC;
