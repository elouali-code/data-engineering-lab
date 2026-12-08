import duckdb
import pytest

from medallion.generate import generate_rows, write_csv
from medallion.pipeline import run
from medallion.quality import Check, QualityError, assert_all_passed, run_checks


@pytest.fixture
def csv_path(tmp_path):
    p = tmp_path / "raw.csv"
    write_csv(generate_rows(1000, seed=1), str(p))
    return str(p)


def test_generator_is_deterministic():
    assert generate_rows(100, seed=7) == generate_rows(100, seed=7)


def test_generator_injects_duplicates():
    rows = generate_rows(500)
    assert len(rows) == 500 + int(500 * 0.03)


def test_pipeline_row_accounting(csv_path):
    s = run(csv_path)
    # Every distinct bronze row ends up in silver or quarantine (duplicates collapse).
    assert s["bronze_orders"] == 1030
    assert s["silver_orders"] > 0 and s["quarantine_orders"] > 0
    assert s["silver_orders"] + s["quarantine_orders"] <= s["bronze_orders"]


def test_silver_is_clean(csv_path, tmp_path):
    db = str(tmp_path / "w.duckdb")
    run(csv_path, db)
    con = duckdb.connect(db)
    assert con.execute("SELECT count(*) - count(DISTINCT order_id) FROM silver_orders").fetchone()[0] == 0
    assert con.execute("SELECT count(DISTINCT country) FROM silver_orders").fetchone()[0] == 4
    reasons = {r[0] for r in con.execute("SELECT DISTINCT reject_reason FROM quarantine_orders").fetchall()}
    assert reasons <= {"invalid_date", "invalid_quantity", "missing_customer_id"}


def test_gold_matches_silver(csv_path, tmp_path):
    db = str(tmp_path / "w.duckdb")
    run(csv_path, db)
    con = duckdb.connect(db)
    a = con.execute("SELECT sum(revenue) FROM gold_daily_revenue").fetchone()[0]
    b = con.execute("SELECT sum(quantity*unit_price) FROM silver_orders").fetchone()[0]
    assert abs(a - b) < 0.01


def test_quality_gate_fails_on_violation():
    con = duckdb.connect()
    con.execute("CREATE TABLE t AS SELECT 1 AS x UNION ALL SELECT 1")
    res = run_checks(con, [Check("unique", "SELECT count(*) - count(DISTINCT x) FROM t")])
    assert res[0].violations == 1
    with pytest.raises(QualityError):
        assert_all_passed(res)


def test_quality_gate_threshold():
    con = duckdb.connect()
    res = run_checks(con, [Check("tolerated", "SELECT 3", max_violations=5)])
    assert res[0].passed
