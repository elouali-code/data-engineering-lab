-- Gaps and islands: streaks of orders on consecutive days per customer.
-- Trick: for consecutive days, (date - row_number) is constant within an island.
WITH daily AS (
    SELECT DISTINCT customer_id, order_date FROM orders
), numbered AS (
    SELECT customer_id, order_date,
           julianday(order_date)
             - ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date) AS grp
    FROM daily
)
SELECT customer_id, MIN(order_date) AS streak_start, MAX(order_date) AS streak_end,
       COUNT(*) AS days
FROM numbered
GROUP BY customer_id, grp
HAVING COUNT(*) >= 2
ORDER BY days DESC, customer_id, streak_start;
