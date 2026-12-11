from cdc.asof import revenue_by_tier_at_order_time
from cdc.generator import generate, generate_orders
from cdc.pipeline import run_incremental
from cdc.scd2 import rebuild_all
from cdc.quality import run_checks


def snapshot(con):
    return con.execute("SELECT * FROM dim_customer ORDER BY customer_id, valid_from").fetchall()


def test_generated_feed_passes_quality_gate_batch_by_batch(con, tmp_path):
    files = generate(tmp_path / "src")
    arrived = tmp_path / "arrived"
    arrived.mkdir()
    for f in files:
        (arrived / f.name).write_text(f.read_text())
        run_incremental(con, arrived)          # raises if a quality check fails
    assert all(r.passed for r in run_checks(con))
    assert con.execute("SELECT count(*) FROM rejected_events").fetchone()[0] == 2


def test_rerun_is_noop(con, tmp_path):
    generate(tmp_path)
    run_incremental(con, tmp_path)
    before = snapshot(con)
    s = run_incremental(con, tmp_path)
    assert s.events_new == 0 and s.keys_rebuilt == 0
    assert snapshot(con) == before


def test_batchwise_equals_single_run_equals_full_rebuild(con, tmp_path):
    from cdc.store import connect
    files = generate(tmp_path / "src")
    arrived = tmp_path / "arrived"
    arrived.mkdir()
    for f in files:
        (arrived / f.name).write_text(f.read_text())
        run_incremental(con, arrived)
    other = connect()
    run_incremental(other, tmp_path / "src")
    assert snapshot(con) == snapshot(other)
    rebuild_all(con)
    assert snapshot(con) == snapshot(other)


def test_revenue_attributed_to_historical_tier(con, tmp_path):
    generate(tmp_path)
    run_incremental(con, tmp_path)
    n = generate_orders(con)
    rows = revenue_by_tier_at_order_time(con)
    assert sum(r[1] for r in rows) == n        # every order lands in exactly one bucket
