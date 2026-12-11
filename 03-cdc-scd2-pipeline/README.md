# 03 - Incremental CDC pipeline with SCD Type 2

**Level: Advanced**

## Goal

Consume a change-data-capture (CDC) log incrementally and maintain a **Slowly Changing Dimension Type 2** table that keeps the full history of every customer, while surviving the problems of real feeds: duplicate delivery, late-arriving and out-of-order events, no-op updates, deletes followed by re-inserts and malformed records. Runs locally with DuckDB, no external service.

## Architecture

```mermaid
flowchart LR
    G[generator.py<br/>synthetic CDC feed] -->|JSONL batches| L[(landing/)]
    L --> I[ingest.py<br/>file checkpoint + event_id dedupe]
    I -->|bad lines| R[(rejected_events)]
    I --> E[(raw_events<br/>append-only log)]
    I -->|affected keys| S[scd2.py<br/>rebuild timeline per key]
    E --> S
    S --> D[(dim_customer<br/>SCD2)]
    D --> Q{quality.py<br/>7 invariants}
    Q -->|fail| X[abort run]
    D --> A[asof.py<br/>point-in-time joins]
    F[(fact_orders)] --> A
```

## Tech stack

Python 3.10+, DuckDB (window functions, transactions), pytest.

## How to run

```bash
cd 03-cdc-scd2-pipeline
make install   # pip install -r requirements.txt
make test      # 23 tests
make demo      # generates a feed, replays it batch by batch, prints checks and a report
```

## How it works

| File | Role |
|------|------|
| `src/cdc/events.py` | `ChangeEvent` contract (op I/U/D, full after-image, `event_ts`, log `offset`), validation, JSONL I/O. |
| `src/cdc/store.py` | DuckDB DDL: `raw_events`, `processed_files` (checkpoint), `rejected_events` (dead letter), `dim_customer`, `fact_orders`. |
| `src/cdc/ingest.py` | Idempotent ingestion: skip already processed files, drop duplicate `event_id`s (across and inside files), send malformed lines to the dead-letter table, return the *affected keys*. |
| `src/cdc/scd2.py` | One SQL statement rebuilds the timeline of the affected keys: order by `(event_ts, offset)`, hash attributes, drop no-op changes with `lag`, compute `valid_to` with `lead`. |
| `src/cdc/quality.py` | Invariants: one current row per key, no overlap, no gap, positive intervals, current rows open-ended, no identical consecutive versions, every key has history. |
| `src/cdc/asof.py` | `customer_as_of` and a fact join that attributes revenue to the tier valid *at order time*. |
| `src/cdc/generator.py` | Deterministic feed containing every anomaly listed above. |
| `src/cdc/pipeline.py`, `cli.py` | Orchestration (ingest -> rebuild -> quality gate) and the demo. |

Key design decision: instead of the classic "close current row / insert new row" merge, we **recompute the history of each touched key from the full log**. A late event must be inserted in the *middle* of a timeline, which a merge cannot do; the rebuild handles it for free, is idempotent, and remains incremental because only touched keys are recomputed. A test proves `incremental == single run == full rebuild`.

Intervals are half-open `[valid_from, valid_to)`; the current row has `valid_to = 9999-12-31`. Deletes are soft: a version with `is_deleted = TRUE` closes the previous one, so history stays queryable.

## Key concepts to study

- CDC (log-based vs query-based), Debezium event envelope, before/after images
- SCD types 1/2/3/6 and when each is appropriate
- Idempotency: checkpoints vs natural keys; at-least-once delivery
- Event time vs processing time, late data, tie-breaking with a log offset
- Window functions (`lag`, `lead`) for change detection and interval building
- Half-open intervals and point-in-time (as-of) joins
- Data quality invariants as executable SQL; dead-letter tables
- Surrogate keys (deterministic hash vs sequence)

## Possible improvements

- Read from a real Kafka/Debezium topic instead of files
- Switch to a true `MERGE` for the common in-order case and rebuild only on late data
- Track `source_ts` vs `ingested_at` to report latency and late-data rate
- Partition the log by date and rebuild only affected partitions at scale
- Add column-level history (SCD6) and a Type 1 "current" view
- Expose quality results as metrics and alert on failures

## Interview questions

1. **Why SCD Type 2 rather than overwriting (Type 1)?** Type 1 loses history, so facts get attributed to today's attributes. Type 2 keeps versions with validity intervals, enabling point-in-time reporting and audits.
2. **How do you make a CDC consumer idempotent?** Use a unique event id as primary key (`ON CONFLICT DO NOTHING`) plus file/offset checkpoints; deterministic rebuilds guarantee that replays produce identical output.
3. **How do you handle late-arriving events?** Order by event time with the log offset as tie-breaker and recompute the key's timeline, so the event is inserted in the right place and neighbouring intervals are re-linked.
4. **Why half-open intervals?** `[from, to)` avoids ambiguity at the boundary: exactly one version matches any timestamp and `valid_to` of one row equals `valid_from` of the next, with no gaps or overlaps.
5. **How would you handle deletes and re-inserts?** Soft deletes: close the open row and add a deleted version; a later insert opens a new version, preserving full lineage. Hard deletes would break historical joins.
