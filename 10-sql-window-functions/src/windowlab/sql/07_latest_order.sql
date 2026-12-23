-- Classic "latest row per key": ROW_NUMBER then filter in an outer query
-- (window functions cannot appear in WHERE directly).
SELECT customer_id, order_id, order_date, amount
FROM (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date DESC, order_id DESC) AS rn
    FROM orders
)
WHERE rn = 1
ORDER BY customer_id;
