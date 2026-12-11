"""SCD Type 2 maintenance driven by the CDC log.

Design choice: *rebuild history per affected key* from the full event log.

A naive "close current row, open a new one" merge breaks as soon as an
event arrives **late** (its ``event_ts`` is older than the current version):
the new row would have to be inserted in the middle of the history.  By
recomputing the timeline of every touched key from the ordered log we get:

* correctness for out-of-order / late-arriving events,
* idempotency (re-running yields the identical table),
* simple logic (one SQL statement) while staying incremental, since only
  keys that received new events are recomputed.

Timeline construction (all in SQL window functions):
1. order events per key by (event_ts, offset);
2. compute a hash of the tracked attributes (+ deleted flag);
3. drop events whose hash equals the previous one (no-op updates);
4. valid_to = next version's valid_from, else the open-end sentinel.
"""
from __future__ import annotations

from typing import Iterable

import duckdb

from .store import OPEN_END

TIMELINE_SQL = f"""
WITH ordered AS (
    SELECT customer_id, event_ts, "offset", op,
           CASE WHEN op = 'D' THEN NULL ELSE name  END AS name,
           CASE WHEN op = 'D' THEN NULL ELSE email END AS email,
           CASE WHEN op = 'D' THEN NULL ELSE city  END AS city,
           CASE WHEN op = 'D' THEN NULL ELSE tier  END AS tier,
           (op = 'D') AS is_deleted
    FROM raw_events
    WHERE customer_id IN (SELECT id FROM affected_keys)
),
hashed AS (
    SELECT *,
           md5(concat_ws('|', coalesce(name, '~'), coalesce(email, '~'),
                              coalesce(city, '~'), coalesce(tier, '~'),
                              CAST(is_deleted AS VARCHAR))) AS row_hash
    FROM ordered
),
changes AS (
    SELECT *,
           lag(row_hash) OVER w AS prev_hash
    FROM hashed
    WINDOW w AS (PARTITION BY customer_id ORDER BY event_ts, "offset")
),
versions AS (
    SELECT * FROM changes
    WHERE prev_hash IS NULL OR prev_hash <> row_hash   -- keep real changes only
)
SELECT
    hash(customer_id::VARCHAR || '@' || event_ts::VARCHAR) AS customer_sk,
    customer_id, name, email, city, tier, is_deleted,
    event_ts AS valid_from,
    coalesce(lead(event_ts) OVER w, TIMESTAMP '{OPEN_END}') AS valid_to,
    lead(event_ts) OVER w IS NULL AS is_current,
    row_hash
FROM versions
WINDOW w AS (PARTITION BY customer_id ORDER BY event_ts, "offset")
"""


def rebuild_keys(con: duckdb.DuckDBPyConnection, keys: Iterable[int]) -> int:
    """Recompute the SCD2 history of ``keys``; returns number of versions written."""
    keys = sorted(set(keys))
    if not keys:
        return 0
    con.execute("CREATE OR REPLACE TEMP TABLE affected_keys (id INTEGER)")
    con.executemany("INSERT INTO affected_keys VALUES (?)", [[k] for k in keys])
    con.execute("BEGIN")
    try:
        con.execute("DELETE FROM dim_customer WHERE customer_id IN (SELECT id FROM affected_keys)")
        con.execute(f"INSERT INTO dim_customer {TIMELINE_SQL}")
        n = con.execute(
            "SELECT count(*) FROM dim_customer WHERE customer_id IN (SELECT id FROM affected_keys)"
        ).fetchone()[0]
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return n


def rebuild_all(con: duckdb.DuckDBPyConnection) -> int:
    """Full refresh, used to verify that incremental == full rebuild."""
    keys = [r[0] for r in con.execute("SELECT DISTINCT customer_id FROM raw_events").fetchall()]
    return rebuild_keys(con, keys)
