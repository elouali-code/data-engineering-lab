-- Rank customers by revenue inside their region.
-- ROW_NUMBER: unique; RANK: ties share a rank, gaps follow; DENSE_RANK: no gaps.
-- Aggregation happens first (CTE), then the window runs over the aggregated rows.
WITH revenue AS (
    SELECT region, customer_id, ROUND(SUM(amount), 2) AS total
    FROM orders GROUP BY region, customer_id
)
SELECT region, customer_id, total,
       ROW_NUMBER() OVER w AS row_num,
       RANK()       OVER w AS rnk,
       DENSE_RANK() OVER w AS dense_rnk
FROM revenue
WINDOW w AS (PARTITION BY region ORDER BY total DESC)
ORDER BY region, row_num;
