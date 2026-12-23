-- 3-month moving average: the current month and the two before it.
-- Note the frame is ROWS-based, so it assumes no missing months.
WITH monthly AS (
    SELECT substr(order_date, 1, 7) AS month, SUM(amount) AS revenue
    FROM orders GROUP BY month
)
SELECT month, ROUND(revenue, 2) AS revenue,
       ROUND(AVG(revenue) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS ma3,
       COUNT(*) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS window_size
FROM monthly
ORDER BY month;
