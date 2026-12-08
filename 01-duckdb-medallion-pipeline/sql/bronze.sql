-- Bronze: raw data landed as-is (all text) + lineage columns. Nothing is dropped.
CREATE OR REPLACE TABLE bronze_orders AS
SELECT *, current_timestamp AS _ingested_at, '{source}' AS _source_file
FROM read_csv('{source}', header = true, all_varchar = true);
