# 13 – Data Quality Expectations

**Level: Beginner**

## Goal
Learn the core idea behind data quality tools (Great Expectations, Soda, dbt tests) by building a tiny version: declarative column checks, severities, a tolerance threshold, a pipeline gate and a quarantine table.

## Architecture
```
orders.csv ──► pandas DataFrame ──► Suite (list of Expectations)
                                       │  each Expectation -> boolean "violation" mask
                                       ▼
                                    Report ──► text + exit code (0 / 1)
                                       │
                                       └──► split(): clean rows | quarantined rows
```

## Tech stack
Python 3, pandas, pytest.

## How to run
```bash
make install
make test
make run                      # prints the report, exit code 1 on the sample data
PYTHONPATH=src python -m dqx data/orders.csv --quarantine data/rejected.csv
```

## How it works
- `src/dqx/expectations.py`: an `Expectation` wraps a function returning a boolean mask (True = bad row). Factories: `not_null`, `unique`, `in_set`, `in_range`, `matches_regex`, `valid_date`. `severity` (`error`/`warn`) and `mostly` (tolerated failure share) are options.
- `src/dqx/suite.py`: `Suite.run` returns a `Report`; only `error` failures make `success` False. `Suite.split` partitions rows into clean and rejected.
- `src/dqx/orders_suite.py`: the rules for the sample dataset (duplicate id, null customer, bad status, negative amount, impossible date 2024-02-30, bad email, outlier amount).
- `src/dqx/__main__.py`: CLI; the exit code lets CI or an orchestrator stop a pipeline.
- `tests/`: unit tests per expectation, plus tests on the sample data and the CLI.

## Key concepts to study
- Validation as masks: counts, rates and samples derive from one boolean Series.
- Severity levels: blocking errors vs informational warnings.
- Thresholds (`mostly`) vs strict checks.
- Quarantine pattern (dead-letter table) vs fail-fast.
- Reading CSV as strings so validation sees the raw values.
- Null semantics: uniqueness ignores nulls; not_null is a separate rule.

## Possible improvements
- Cross-column and cross-table checks (referential integrity).
- Persist results over time and alert on trends.
- Schema checks (types, required columns) and YAML-defined suites.
- Distribution checks (row count, freshness, mean drift).

## Interview questions
1. **Why separate `error` and `warn`?** Not every anomaly should stop a pipeline; warnings are tracked without blocking delivery.
2. **Quarantine or fail the whole batch?** Quarantine when bad rows are isolated and consumers tolerate partial data; fail fast when correctness of the whole batch matters (finance totals).
3. **Why `duplicated(keep=False)`?** To flag every row in a duplicate group, since we cannot know which one is right.
4. **What does `mostly=0.95` mean and when use it?** Up to 5% of rows may fail; useful for noisy sources where perfection is unrealistic.
5. **Where do data quality checks belong in a pipeline?** At layer boundaries (after ingestion, before publishing), with results stored and the exit code or task state gating downstream jobs.
