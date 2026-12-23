-- Running total per customer. Aggregate window + ORDER BY + explicit ROWS frame.
-- order_id breaks ties so the frame is deterministic.
SELECT customer_id, order_id, order_date, amount,
       ROUND(SUM(amount) OVER (
           PARTITION BY customer_id
           ORDER BY order_date, order_id
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) , 2) AS running_total
FROM orders
ORDER BY customer_id, order_date, order_id;
