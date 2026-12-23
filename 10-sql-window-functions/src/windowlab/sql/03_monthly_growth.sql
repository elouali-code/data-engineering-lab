-- Month-over-month growth with LAG. NULL for the first month (no previous row).
WITH monthly AS (
    SELECT substr(order_date, 1, 7) AS month, ROUND(SUM(amount), 2) AS revenue
    FROM orders GROUP BY month
)
SELECT month, revenue,
       LAG(revenue) OVER (ORDER BY month) AS prev_revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
             / LAG(revenue) OVER (ORDER BY month), 2) AS mom_pct
FROM monthly
ORDER BY month;
