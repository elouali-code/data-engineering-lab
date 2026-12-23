-- NTILE quartiles, share of total and cumulative share (Pareto view).
WITH per_customer AS (
    SELECT customer_id, ROUND(SUM(amount), 2) AS total, COUNT(*) AS n_orders
    FROM orders GROUP BY customer_id
)
SELECT customer_id, total, n_orders,
       NTILE(4) OVER (ORDER BY total DESC) AS quartile,
       ROUND(100.0 * total / SUM(total) OVER (), 2) AS pct_of_total,
       ROUND(100.0 * SUM(total) OVER (ORDER BY total DESC, customer_id) / SUM(total) OVER (), 2) AS cum_pct
FROM per_customer
ORDER BY total DESC, customer_id;
