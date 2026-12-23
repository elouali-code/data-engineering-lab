# 10 — SQL Window Functions Lab

![Level: Beginner](https://img.shields.io/badge/Level-Beginner-brightgreen)

## Goal
Learn SQL window functions by solving seven classic analytics problems on a small orders dataset. Runs with only Python's standard-library `sqlite3` (SQLite ≥ 3.25), so there is nothing to install except `pytest`.

## Architecture
```
data/orders.csv  (159 rows, seeded generator)
      │  db.connect()
      ▼
in-memory SQLite  ──►  src/windowlab/sql/NN_*.sql  ──►  list of dict rows
                                                          │
                                  tests/ compare each result to a pure-Python oracle
```

## Tech stack
Python 3, sqlite3 (stdlib), pytest.

## How to run
```bash
cd 10-sql-window-functions
make install   # pytest only
make run       # runs all 7 exercises, prints first rows
make test      # 10 tests
PYTHONPATH=src python -m windowlab 05_order_streaks   # one exercise
make data      # regenerate data/orders.csv (deterministic)
```

## How it works
| File | Concept |
|------|---------|
| `01_running_total.sql` | `SUM() OVER (PARTITION BY … ORDER BY … ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)` |
| `02_rank_customers_in_region.sql` | `ROW_NUMBER` vs `RANK` vs `DENSE_RANK`, named `WINDOW` clause, aggregate-then-window via CTE |
| `03_monthly_growth.sql` | `LAG` for month-over-month %, NULL on first row |
| `04_moving_average.sql` | Sliding `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` frame, warm-up rows |
| `05_order_streaks.sql` | Gaps and islands: `date − ROW_NUMBER()` is constant inside a streak |
| `06_customer_segments.sql` | `NTILE(4)`, share of total with an empty `OVER ()`, cumulative share |
| `07_latest_order.sql` | Latest row per key with `ROW_NUMBER() = 1` in an outer query |

`db.py` loads the CSV and executes a `.sql` file. `generate.py` builds the seeded dataset. Each test re-computes the answer in plain Python and compares, so the tests teach what each query *means*.

## Key concepts to study
- A window function keeps every input row; `GROUP BY` collapses them.
- `PARTITION BY` = groups, `ORDER BY` = order inside the group, frame = which rows are visible.
- Default frame with `ORDER BY` is `RANGE … CURRENT ROW` (peers included); use explicit `ROWS` for determinism.
- Execution order: FROM → WHERE → GROUP BY → HAVING → window → SELECT → ORDER BY. Hence the outer query to filter on a window result.
- Add a unique tie-breaker (`order_id`) to every `ORDER BY` in a window.

## Possible improvements
- Port the queries to DuckDB/Postgres and compare plans.
- Use `RANGE` frames with date intervals to handle missing months.
- Add `PERCENT_RANK`, `CUME_DIST`, `LEAD`, `FIRST_VALUE`/`LAST_VALUE` exercises (and the `LAST_VALUE` frame trap).
- Sessionization by inactivity gap instead of consecutive days.

## Interview questions
1. **How does a window function differ from GROUP BY?** It computes over related rows but keeps one output row per input row; GROUP BY collapses rows.
2. **ROW_NUMBER vs RANK vs DENSE_RANK?** ROW_NUMBER is always unique; RANK gives ties the same number and skips after (1,1,3); DENSE_RANK does not skip (1,1,2).
3. **Why can't you put a window function in WHERE?** WHERE runs before windows are computed; wrap in a subquery/CTE and filter outside (or use QUALIFY where supported).
4. **ROWS vs RANGE frames?** ROWS counts physical rows; RANGE includes all peers with equal ORDER BY value, so running totals can jump for ties.
5. **How do you find consecutive-day streaks?** Gaps and islands: subtract `ROW_NUMBER()` from the date; rows in one streak share the same difference, then GROUP BY it.
