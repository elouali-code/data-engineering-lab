"""DuckDB schema for the CDC pipeline.

Layers
------
raw_events      append-only change log (PK event_id => idempotent ingest)
processed_files checkpoint: which landing files were already consumed
dim_customer    SCD Type 2 dimension (rebuilt per affected key)
fact_orders     simple fact table used to demonstrate point-in-time joins
rejected_events events that failed validation (dead-letter table)
"""
from __future__ import annotations

import duckdb

OPEN_END = "9999-12-31 00:00:00"  # sentinel valid_to for the current version

DDL = f"""
CREATE TABLE IF NOT EXISTS raw_events (
    event_id    VARCHAR PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    op          VARCHAR NOT NULL,
    event_ts    TIMESTAMP NOT NULL,
    "offset"    BIGINT NOT NULL,
    name        VARCHAR,
    email       VARCHAR,
    city        VARCHAR,
    tier        VARCHAR,
    source_file VARCHAR,
    ingested_at TIMESTAMP DEFAULT current_timestamp
);
CREATE TABLE IF NOT EXISTS processed_files (
    file_name    VARCHAR PRIMARY KEY,
    n_events     INTEGER,
    n_new        INTEGER,
    processed_at TIMESTAMP DEFAULT current_timestamp
);
CREATE TABLE IF NOT EXISTS rejected_events (
    source_file VARCHAR,
    raw_line    VARCHAR,
    reason      VARCHAR
);
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_sk UBIGINT,
    customer_id INTEGER NOT NULL,
    name        VARCHAR,
    email       VARCHAR,
    city        VARCHAR,
    tier        VARCHAR,
    is_deleted  BOOLEAN NOT NULL,
    valid_from  TIMESTAMP NOT NULL,
    valid_to    TIMESTAMP NOT NULL,   -- '{OPEN_END}' while current
    is_current  BOOLEAN NOT NULL,
    row_hash    VARCHAR NOT NULL
);
CREATE TABLE IF NOT EXISTS fact_orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    order_ts    TIMESTAMP NOT NULL,
    amount      DOUBLE NOT NULL
);
"""


def connect(path: str = ":memory:") -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(path)
    con.execute(DDL)
    return con
