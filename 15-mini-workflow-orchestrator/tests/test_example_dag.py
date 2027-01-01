from datetime import date

from orchestrator import Schedule, backfill, run_dag_run
from orchestrator.cli import main
from orchestrator.example_dag import build_dag


def test_example_dag_is_valid():
    build_dag().validate()


def test_flaky_fx_extract_recovers_via_retries(store):
    rep = run_dag_run(build_dag(), date(2026, 1, 2), store, sleep=lambda s: None)
    assert rep.state == "success"
    assert rep.attempts["extract_fx"] == 3  # even day: two timeouts then OK
    assert rep.states["alert_on_failure"] == "skipped"
    assert rep.states["weekend_report"] == "skipped"  # Friday


def test_weekend_report_runs_on_saturday(store):
    rep = run_dag_run(build_dag(), date(2026, 1, 3), store, sleep=lambda s: None)
    assert rep.states["weekend_report"] == "success"


def test_poison_date_alerts_and_cleans_up_then_resumes(store, monkeypatch):
    d = date(2026, 1, 7)
    monkeypatch.setenv("ORCH_POISON_DATE", d.isoformat())
    rep = run_dag_run(build_dag(), d, store, sleep=lambda s: None)
    assert rep.state == "failed"
    assert rep.states["load"] == "upstream_failed"
    assert rep.states["alert_on_failure"] == "success"
    assert rep.states["cleanup"] == "success"
    monkeypatch.delenv("ORCH_POISON_DATE")
    fixed = run_dag_run(build_dag(), d, store, sleep=lambda s: None)
    assert fixed.state == "success"
    assert fixed.attempts["extract_orders"] == 1  # reused, not recomputed


def test_results_are_deterministic_per_date(store):
    from orchestrator import StateStore
    other = StateStore()
    d = date(2026, 1, 9)
    run_dag_run(build_dag(), d, store, sleep=lambda s: None)
    run_dag_run(build_dag(), d, other, sleep=lambda s: None)
    assert store.results("daily_sales", d)["load"] == other.results("daily_sales", d)["load"]


def test_week_backfill_all_succeed(store):
    rep = backfill(build_dag(), Schedule(date(2026, 1, 1)), store,
                   date(2026, 1, 1), date(2026, 1, 7), sleep=lambda s: None)
    assert rep.count("ran_success") == 7


def test_cli_graph_and_run(capsys, tmp_path):
    assert main(["graph"]) == 0
    assert "extract_orders" in capsys.readouterr().out
    db = str(tmp_path / "s.db")
    assert main(["--db", db, "run", "--date", "2026-01-03"]) == 0
    assert main(["--db", db, "status"]) == 0
    assert "2026-01-03  success" in capsys.readouterr().out
