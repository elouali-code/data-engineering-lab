from datetime import date, timedelta

import pytest

from conftest import D
from orchestrator import DAG, Schedule, StateStore, backfill, due_dates, run_dag_run


def ok(ctx):
    return 1


def simple_dag(fn=ok, depends_on_past=False):
    dag = DAG("s", depends_on_past=depends_on_past)
    dag.add_task("t", fn)
    return dag


def test_schedule_parse():
    s = Schedule.parse(date(2026, 1, 1), "@weekly")
    assert s.step_days == 7
    assert Schedule.parse(date(2026, 1, 1), "every 3d").step_days == 3
    with pytest.raises(ValueError):
        Schedule.parse(date(2026, 1, 1), "* * * * *")
    with pytest.raises(ValueError):
        Schedule.parse(date(2026, 1, 1), "every 0d")


def test_due_dates_wait_for_interval_end():
    s = Schedule(date(2026, 1, 1), 1)
    # on Jan 4 the Jan 3 interval [3, 4) has just ended -> Jan 1..3 are due
    assert due_dates(s, date(2026, 1, 4)) == [date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)]
    assert due_dates(s, date(2026, 1, 1)) == []


def test_weekly_grid():
    s = Schedule(date(2026, 1, 1), 7)
    assert s.dates_between(date(2026, 1, 2), date(2026, 1, 31)) == [
        date(2026, 1, 8), date(2026, 1, 15), date(2026, 1, 22), date(2026, 1, 29)]


def test_backfill_runs_each_date_once(store):
    dag = simple_dag()
    s = Schedule(date(2026, 1, 1))
    rep = backfill(dag, s, store, date(2026, 1, 1), date(2026, 1, 4))
    assert rep.count("ran_success") == 4
    again = backfill(dag, s, store, date(2026, 1, 1), date(2026, 1, 6))
    assert again.count("already_done") == 4 and again.count("ran_success") == 2


def test_backfill_without_depends_on_past_continues_after_failure(store):
    def fail_on_jan2(ctx):
        if ctx.logical_date == date(2026, 1, 2):
            raise RuntimeError("bad day")

    dag = simple_dag(fail_on_jan2)
    rep = backfill(dag, Schedule(date(2026, 1, 1)), store, date(2026, 1, 1), date(2026, 1, 3))
    assert [o for _, o in rep.outcomes] == ["ran_success", "ran_failed", "ran_success"]


def test_depends_on_past_blocks_later_dates_then_recovers(store):
    bad = {"on": True}

    def fn(ctx):
        if bad["on"] and ctx.logical_date == date(2026, 1, 2):
            raise RuntimeError("bad day")

    dag = simple_dag(fn, depends_on_past=True)
    s = Schedule(date(2026, 1, 1))
    rep = backfill(dag, s, store, date(2026, 1, 1), date(2026, 1, 4))
    assert [o for _, o in rep.outcomes] == ["ran_success", "ran_failed", "blocked", "blocked"]
    bad["on"] = False  # fix the bug, re-run the same range
    rep = backfill(dag, s, store, date(2026, 1, 1), date(2026, 1, 4))
    assert [o for _, o in rep.outcomes] == ["already_done", "ran_success", "ran_success", "ran_success"]


def test_state_persists_across_store_instances(tmp_path):
    db = str(tmp_path / "state.db")
    dag = simple_dag()
    run_dag_run(dag, D, StateStore(db))
    reopened = StateStore(db)
    assert reopened.run_state("s", D) == "success"
    assert reopened.results("s", D) == {"t": 1}
    assert reopened.runs("s") == [(D, "success")]


def test_clear_run_forces_full_recompute(store):
    counter = {"n": 0}

    def fn(ctx):
        counter["n"] += 1

    dag = simple_dag(fn)
    run_dag_run(dag, D, store)
    run_dag_run(dag, D, store)  # resume: task already succeeded
    assert counter["n"] == 1
    store.clear_run("s", D)
    run_dag_run(dag, D, store)
    assert counter["n"] == 2


def test_unserializable_results_are_stringified(store):
    dag = DAG("s")
    dag.add_task("t", lambda ctx: {"when": D, "s": {1, 2}.__class__.__name__})
    run_dag_run(dag, D, store)
    assert store.results("s", D)["t"]["when"] == D.isoformat()
