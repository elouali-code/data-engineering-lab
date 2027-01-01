# 15 - Mini Workflow Orchestrator

**Level: Advanced**

## Goal
Understand what an orchestrator such as Airflow actually does by building the core of one: a DAG model with validation, a parallel executor with retries and trigger rules, persistent run state, idempotent resume, and a scheduler with backfill and `depends_on_past`. Pure standard library (SQLite, threads); the only dependency is pytest.

## Architecture

```
            build_dag()  (example_dag.py)
                 |
                 v
   +-------------------------+        +-----------------------------+
   | dag.py                  |        | scheduler.py                |
   |  Task, DAG, Context     |        |  Schedule, due_dates        |
   |  validate / toposort    |        |  backfill (idempotent,      |
   |  levels / downstream    |        |   depends_on_past)          |
   +------------+------------+        +--------------+--------------+
                |                                    | one call per logical date
                v                                    v
        +---------------------------------------------------+
        | runner.py  run_dag_run(dag, date, store)          |
        |   decide() trigger rules -> run / skip / upstream_failed
        |   ThreadPoolExecutor, retries + exponential backoff
        +-----------------------+---------------------------+
                                |  states, results ("XComs"), attempts
                                v
                    +-----------------------+
                    | state.py  (SQLite)    |
                    |  dag_runs             |
                    |  task_instances       |
                    +-----------------------+
```

## Tech stack
Python 3.10+, `concurrent.futures`, `sqlite3`, pytest. No external services.

## How to run
```bash
make install     # pytest only
make test        # 37 tests
make demo        # prints the DAG, runs one logical date
make backfill    # runs 2026-01-01..2026-01-05 into .orchestrator.db
make status      # lists stored runs

# Simulate a bug on one day, then fix it and resume:
ORCH_POISON_DATE=2026-01-02 PYTHONPATH=src python3 -m orchestrator.cli --db x.db run --date 2026-01-02   # FAILED
PYTHONPATH=src python3 -m orchestrator.cli --db x.db run --date 2026-01-02                                # only failed tasks re-run
```

## How it works
- `src/orchestrator/dag.py` - `DAG.add_task` / `@dag.task` register tasks. `validate()` rejects unknown deps, self-deps and cycles; `topological_order()` is Kahn's algorithm with deterministic tie-breaking; `levels()` shows what can run in parallel. Tasks receive a `Context` (logical date, attempt number, `ctx.pull(upstream_id)` to read upstream return values).
- `src/orchestrator/runner.py` - the heart. `decide(task, dep_states)` is a **pure function** mapping upstream states and a trigger rule to `wait | run | skipped | upstream_failed`, which makes the rules easy to unit-test. `run_dag_run` loops: schedule every task whose decision is `run`, wait for `FIRST_COMPLETED`, persist, repeat. `execute_task` implements retries with backoff `delay * backoff^(n-1)`; the sleep function is injected so tests never wait.
- `src/orchestrator/state.py` - SQLite metadata DB, one lock shared by worker threads. Task return values are stored as JSON and become the inputs of downstream tasks.
- **Idempotent resume**: at the start of a run, everything not `success` is deleted from the store; successful tasks are kept and not re-executed. Re-running a half-failed day only redoes the broken part.
- `src/orchestrator/scheduler.py` - `Schedule` is a date grid (`@daily`, `@weekly`, `every Nd`). `due_dates` applies the Airflow rule that the run for date D fires only after its interval `[D, D+step)` ends. `backfill` runs missing dates oldest first, skips dates already successful and, with `depends_on_past`, blocks later dates after a failure.
- `src/orchestrator/example_dag.py` - a daily sales ETL with a flaky API (retries), a weekend-only task (`SkipTask`), an `one_failed` alert and an `all_done` cleanup.

## Key concepts to study
- DAGs, topological sorting, cycle detection
- Task states and trigger rules (`all_success`, `all_done`, `one_failed`, `none_failed`)
- Retries, exponential backoff, and why sleep should be injectable
- Logical date vs wall-clock time; data intervals
- Idempotency: safe re-runs, clear vs resume, backfill
- `depends_on_past` and why it turns one failure into a blockage
- Metadata database as the source of truth; thread-safety of shared state
- Passing small data between tasks (XCom) vs large data via storage

## Possible improvements
- Task timeouts and per-task resource pools / concurrency limits
- Process-based or remote executors instead of threads
- Cron expressions and sub-daily intervals; `max_active_runs`
- Sensors (wait for a file/partition) and dynamic task mapping
- Cancel-on-first-failure mode, run-level callbacks, a Gantt-style timing view
- Store start/end timestamps per task and expose SLAs

## Interview questions
1. **What is a DAG and why must it be acyclic?** Tasks are nodes and dependencies are edges; a cycle would mean a task transitively waits for itself, so no valid execution order exists. Kahn's algorithm detects this when nodes remain with non-zero in-degree.
2. **What does "logical date" mean and why does the run for Jan 1 execute on Jan 2?** It is the start of the data interval the run processes. Data for the interval is only complete once it ends, so the run fires after `D + step`. It also makes runs reproducible: re-running uses the same date, not "now".
3. **How do you make retries and re-runs safe?** Tasks must be idempotent (overwrite/upsert partitions, not append). The orchestrator helps by keeping successful task results and re-running only failed ones; retries use exponential backoff to avoid hammering a struggling service.
4. **What is the difference between `failed`, `upstream_failed` and `skipped`, and what are trigger rules for?** `failed` means the task ran and raised after all retries; `upstream_failed` means it never ran because a dependency failed; `skipped` is a deliberate no-op. Trigger rules let cleanup (`all_done`) or alerting (`one_failed`) tasks run even when upstream did not succeed.
5. **What does `depends_on_past` do and what is the trade-off?** A run waits for the previous run to succeed, which protects cumulative or incremental logic from gaps, but one failure blocks every later date until fixed, and it serializes backfills.
