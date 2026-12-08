"""Tiny data-quality framework: each check is a SQL query returning the number of violations."""
from dataclasses import dataclass

import duckdb


@dataclass
class Check:
    name: str
    sql: str            # must return a single integer: number of violating rows
    max_violations: int = 0


@dataclass
class Result:
    name: str
    violations: int
    passed: bool


SILVER_CHECKS = [
    Check("order_id unique", "SELECT count(*) - count(DISTINCT order_id) FROM silver_orders"),
    Check("no null keys", "SELECT count(*) FROM silver_orders WHERE order_id IS NULL OR customer_id IS NULL"),
    Check("quantity positive", "SELECT count(*) FROM silver_orders WHERE quantity <= 0"),
    Check("country normalised", "SELECT count(*) FROM silver_orders WHERE country <> upper(trim(country))"),
]

GOLD_CHECKS = [
    Check(
        "revenue reconciles with silver",
        """SELECT CAST(abs((SELECT sum(revenue) FROM gold_daily_revenue)
                  - (SELECT sum(quantity * unit_price) FROM silver_orders)) > 0.01 AS INTEGER)""",
    ),
    Check("ltv ranks start at 1", "SELECT CAST(min(ltv_rank) <> 1 AS INTEGER) FROM gold_customer_ltv"),
]


def run_checks(con: duckdb.DuckDBPyConnection, checks: list[Check]) -> list[Result]:
    results = []
    for c in checks:
        v = con.execute(c.sql).fetchone()[0] or 0
        results.append(Result(c.name, int(v), v <= c.max_violations))
    return results


class QualityError(RuntimeError):
    pass


def assert_all_passed(results: list[Result]) -> None:
    failed = [r for r in results if not r.passed]
    if failed:
        raise QualityError("; ".join(f"{r.name} ({r.violations})" for r in failed))
