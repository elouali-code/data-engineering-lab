"""Orchestrates bronze -> silver -> gold with quality gates between layers."""
import argparse
from pathlib import Path

import duckdb

from .quality import GOLD_CHECKS, SILVER_CHECKS, assert_all_passed, run_checks

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"


def run_sql(con: duckdb.DuckDBPyConnection, name: str, **params) -> None:
    sql = (SQL_DIR / name).read_text().format(**params)
    con.execute(sql)  # DuckDB executes multi-statement scripts


def run(input_csv: str, db_path: str = ":memory:") -> dict:
    con = duckdb.connect(db_path)
    run_sql(con, "bronze.sql", source=input_csv.replace("'", "''"))
    run_sql(con, "silver.sql")
    assert_all_passed(run_checks(con, SILVER_CHECKS))   # gate: stop before publishing gold
    run_sql(con, "gold.sql")
    assert_all_passed(run_checks(con, GOLD_CHECKS))
    stats = {
        t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        for t in ["bronze_orders", "silver_orders", "quarantine_orders",
                  "gold_daily_revenue", "gold_customer_ltv"]
    }
    con.close()
    return stats


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--db", default="data/warehouse.duckdb")
    a = ap.parse_args()
    for table, n in run(a.input, a.db).items():
        print(f"{table:<22}{n:>8}")


if __name__ == "__main__":
    main()
