# 07 - Polars CSV Cleaning

**Level: Beginner**

## Goal
Learn the core of data cleaning with Polars on one dirty customers CSV: whitespace, casing, mixed date and number formats, duplicates, invalid values, imputation, and a reject file that explains *why* rows were dropped.

## Architecture
```
data/customers_raw.csv (all columns read as text)
   |
   v  strip_and_normalize_text -> standardize_fields -> parse_dates
   |  -> parse_numbers -> deduplicate -> add_reject_reason
   v
 +-- reject_reason != null --> customers_rejects.csv (audit trail)
 +-- valid rows --> impute (median) --> customers_clean.csv
```

## Tech stack
Python 3.10+, Polars, pytest.

## How to run
```bash
cd 07-polars-csv-cleaning
make install
make test
make run      # writes data/customers_clean.csv and data/customers_rejects.csv
```

## How it works
- `src/csvclean/cleaning.py`: each step is a pure `DataFrame -> DataFrame` function, chained with `.pipe`. `clean()` returns `(clean, rejects)`.
- `load_raw` reads everything as strings (`infer_schema=False`) so dirty values are never silently coerced by type inference.
- `parse_dates` uses `pl.coalesce` over several `str.to_date(fmt, strict=False)` expressions.
- `add_reject_reason` uses `when/then` chains: first failing rule wins, null means valid.
- `impute` runs only on valid rows so rejected garbage (e.g. age 230) never skews the median.
- `src/csvclean/__main__.py`: small CLI. `tests/test_cleaning.py`: unit test per step plus end-to-end invariants.

## Key concepts to study
- Expression API (`pl.col`, `with_columns`, `when/then/otherwise`)
- Eager vs lazy evaluation (here eager; see improvements)
- Parse, don't guess: strict vs non-strict casts
- Reject tables / dead-letter data instead of silent drops
- Order of operations: dedupe, validate, then impute
- Testing pure transformation functions

## Possible improvements
- Switch to `scan_csv` + LazyFrame for large files
- Define a schema contract (pandera-style) and fail on drift
- Handle ambiguous dates (`01/02/2023`) with a per-source setting
- Report data quality metrics (null rates per column)
- Make the dedupe rule keep the latest record, not the first

## Interview questions
1. **Why read a CSV as strings first?** Type inference can coerce or fail on dirty values; parsing explicitly lets you control and log failures.
2. **Why `strict=False` when parsing?** Bad values become null instead of raising, so they can be routed to rejects.
3. **Why impute after validation?** Invalid rows would pollute statistics such as the median.
4. **Polars vs pandas?** Polars is columnar (Arrow), multi-threaded, has a lazy optimizer and an expression API; pandas is eager and single-threaded by default.
5. **Why keep a rejects file?** Auditability: you can explain, fix upstream and reprocess every dropped row.
