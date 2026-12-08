# 01 - DuckDB Medallion Pipeline

## Goal
Build a small batch ELT pipeline that follows the **medallion architecture** (bronze / silver / gold) with DuckDB, including a quarantine table for rejected rows and SQL-based **data quality gates** between layers. Everything runs locally with generated data.

## Architecture
```mermaid
flowchart LR
    G[generate.py<br/>dirty CSV] --> B[(bronze_orders<br/>raw, all text)]
    B --> S[(silver_typed)]
    S --> Q[(quarantine_orders<br/>+ reject_reason)]
    S --> SO[(silver_orders<br/>clean, deduplicated)]
    SO --> C1{quality gate<br/>silver}
    C1 --> GD[(gold_daily_revenue<br/>gold_customer_ltv)]
    GD --> C2{quality gate<br/>gold}
```

## Tech stack
Python 3.10+, DuckDB (embedded OLAP engine), pytest, Make.

## How to run
```bash
cd 01-duckdb-medallion-pipeline
make install     # pip install -r requirements.txt
make data        # generate data/raw_orders.csv (5000 rows + 3% duplicates)
make run         # run the pipeline -> data/warehouse.duckdb
make test        # 7 tests
```
Inspect results: `python -c "import duckdb; print(duckdb.connect('data/warehouse.duckdb').sql('select * from gold_customer_ltv order by ltv_rank limit 5'))"`

## How it works
- `src/medallion/generate.py` - seeded generator injecting realistic defects: duplicate rows, corrupted dates, negative quantities, missing customer ids, inconsistent country casing/whitespace.
- `sql/bronze.sql` - reads the CSV with `all_varchar` so nothing can fail on load; adds lineage columns (`_ingested_at`, `_source_file`).
- `sql/silver.sql` - `TRY_CAST` converts types (bad values become NULL instead of crashing), normalises country, routes invalid rows to `quarantine_orders` with a reason, and deduplicates with `DISTINCT`.
- `sql/gold.sql` - business aggregates: daily revenue per country and customer lifetime value with a window `rank()`.
- `src/medallion/quality.py` - each check is a SQL query that returns a violation count; `assert_all_passed` raises `QualityError` and stops the run before downstream layers are published.
- `src/medallion/pipeline.py` - orchestrates the layers and the gates.
- `tests/test_pipeline.py` - determinism, row accounting, cleanliness of silver, gold/silver reconciliation, gate behaviour.

## Key concepts to study
- Medallion architecture and why bronze keeps raw data untouched (replayability).
- Schema-on-read vs. typed schemas; `TRY_CAST` for tolerant parsing.
- Quarantine / dead-letter tables vs. silently dropping data.
- Idempotency (`CREATE OR REPLACE`) so reruns give the same result.
- Data quality dimensions: uniqueness, validity, completeness, consistency, reconciliation.
- Quality gates (fail fast) vs. warnings with thresholds (`max_violations`).
- Columnar, vectorised in-process engines (DuckDB) vs. client-server warehouses.

## Possible improvements
- Incremental loads with a watermark / `MERGE`-style upserts instead of full rebuilds.
- Deduplicate on business key with `ROW_NUMBER()` keeping the latest record, not only exact duplicates.
- Export gold to Parquet partitioned by date; add an orchestrator (Airflow/Dagster).
- Persist quality results to a table for trending; add freshness checks.
- Port SQL to dbt models with built-in tests.

## Interview questions
1. **Why keep a bronze layer?** It stores raw data unchanged, so you can reprocess after fixing logic bugs and keep an audit trail.
2. **Why `TRY_CAST` rather than `CAST`?** A single bad value would fail the whole batch; `TRY_CAST` yields NULL so the row can be quarantined and the load continues.
3. **Why quarantine instead of deleting bad rows?** It keeps visibility into data issues, allows fixes and reprocessing, and supports reconciliation (in = out + rejected + duplicates).
4. **How do you make the pipeline idempotent?** Rebuild tables with `CREATE OR REPLACE` (or upsert on a key) so reruns never double-count.
5. **When would you pick DuckDB over Spark?** For single-node workloads up to hundreds of GB: no cluster, very fast columnar execution; Spark is needed when data or compute must be distributed.
