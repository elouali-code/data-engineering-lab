-- Gold: business-level aggregates ready for BI.
CREATE OR REPLACE TABLE gold_daily_revenue AS
SELECT order_date, country,
       count(*)                          AS orders,
       sum(quantity * unit_price)        AS revenue
FROM silver_orders
GROUP BY ALL;

CREATE OR REPLACE TABLE gold_customer_ltv AS
SELECT customer_id,
       count(*)                          AS orders,
       sum(quantity * unit_price)        AS lifetime_value,
       min(order_date)                   AS first_order,
       max(order_date)                   AS last_order,
       rank() OVER (ORDER BY sum(quantity * unit_price) DESC) AS ltv_rank
FROM silver_orders
GROUP BY customer_id;
