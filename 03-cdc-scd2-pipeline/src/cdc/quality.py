"""Data quality gates for the SCD2 dimension.

Each check returns the *violating rows*; an empty list means the check passed.
These are the invariants every correct SCD2 table must satisfy.
"""
from __future__ import annotations

from dataclasses import dataclass

import duckdb

from .store import OPEN_END

CHECKS: dict[str, str] = {
    "exactly_one_current_per_key": """
        SELECT customer_id, count(*) AS n_current FROM dim_customer
        WHERE is_current GROUP BY customer_id HAVING count(*) <> 1
    """,
    "no_overlapping_intervals": """
        SELECT a.customer_id, a.valid_from, b.valid_from AS other_from
        FROM dim_customer a JOIN dim_customer b
          ON a.customer_id = b.customer_id AND a.valid_from < b.valid_from
         AND b.valid_from < a.valid_to
    """,
    "no_gaps_between_versions": """
        SELECT customer_id, valid_to, next_from FROM (
            SELECT customer_id, valid_to,
                   lead(valid_from) OVER (PARTITION BY customer_id ORDER BY valid_from) AS next_from
            FROM dim_customer)
        WHERE next_from IS NOT NULL AND next_from <> valid_to
    """,
    "interval_is_positive": """
        SELECT customer_id, valid_from, valid_to FROM dim_customer WHERE valid_from >= valid_to
    """,
    "current_rows_are_open_ended": f"""
        SELECT customer_id FROM dim_customer
        WHERE is_current <> (valid_to = TIMESTAMP '{OPEN_END}')
    """,
    "no_consecutive_identical_versions": """
        SELECT customer_id, valid_from FROM (
            SELECT customer_id, valid_from, row_hash,
                   lag(row_hash) OVER (PARTITION BY customer_id ORDER BY valid_from) AS prev
            FROM dim_customer) WHERE prev = row_hash
    """,
    "every_key_in_log_has_history": """
        SELECT DISTINCT customer_id FROM raw_events
        WHERE customer_id NOT IN (SELECT customer_id FROM dim_customer)
    """,
}


@dataclass
class CheckResult:
    name: str
    passed: bool
    violations: list[tuple]


def run_checks(con: duckdb.DuckDBPyConnection) -> list[CheckResult]:
    out = []
    for name, sql in CHECKS.items():
        rows = con.execute(sql).fetchall()
        out.append(CheckResult(name, not rows, rows[:5]))
    return out


def assert_quality(con: duckdb.DuckDBPyConnection) -> None:
    failed = [r for r in run_checks(con) if not r.passed]
    if failed:
        msg = "; ".join(f"{r.name}: {r.violations}" for r in failed)
        raise AssertionError(f"Data quality gate failed: {msg}")
