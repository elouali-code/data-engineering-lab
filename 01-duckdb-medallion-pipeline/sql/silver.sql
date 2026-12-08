-- Silver: typed, cleaned, deduplicated. Bad rows go to a quarantine table, not the void.
CREATE OR REPLACE TABLE silver_typed AS
SELECT
    TRY_CAST(order_id AS INTEGER)            AS order_id,
    TRY_CAST(NULLIF(customer_id, '') AS INTEGER) AS customer_id,
    product_id,
    TRY_CAST(quantity AS INTEGER)            AS quantity,
    TRY_CAST(unit_price AS DECIMAL(10, 2))   AS unit_price,
    TRY_CAST(order_date AS DATE)             AS order_date,
    upper(trim(country))                     AS country
FROM bronze_orders;

CREATE OR REPLACE TABLE quarantine_orders AS
SELECT *,
       CASE
         WHEN order_id IS NULL THEN 'missing_order_id'
         WHEN customer_id IS NULL THEN 'missing_customer_id'
         WHEN order_date IS NULL THEN 'invalid_date'
         WHEN quantity IS NULL OR quantity <= 0 THEN 'invalid_quantity'
       END AS reject_reason
FROM silver_typed
WHERE order_id IS NULL OR customer_id IS NULL OR order_date IS NULL
   OR quantity IS NULL OR quantity <= 0;

-- DISTINCT removes the exact duplicates created by at-least-once ingestion.
CREATE OR REPLACE TABLE silver_orders AS
SELECT DISTINCT *
FROM silver_typed
WHERE order_id IS NOT NULL AND customer_id IS NOT NULL AND order_date IS NOT NULL
  AND quantity > 0;
