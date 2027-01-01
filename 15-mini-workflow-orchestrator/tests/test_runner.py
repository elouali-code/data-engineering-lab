import threading
import time

from conftest import D
from orchestrator import DAG, SkipTask, run_dag_run
from orchestrator.runner import decide
from orchestrator.dag import Task


def ok(ctx):
    return ctx.task_id


def boom(ctx):
    raise RuntimeError("boom")


def test_values_flow_between_tasks(store):
    dag = DAG("x")
    dag.add_task("a", lambda ctx: 20)
    dag.add_task("b", lambda ctx: ctx.pull("a") + 1, deps=["a"])
    dag.add_task("c", lambda ctx: ctx.pull("b") * 2, deps=["b"])
    rep = run_dag_run(dag, D, store)
    assert rep.state == "success"
    assert store.results("x", D) == {"a": 20, "b": 21, "c": 42}


def test_task_only_sees_its_declared_upstreams(store):
    dag = DAG("x")
    dag.add_task("a", lambda ctx: 1)
    dag.add_task("b", lambda ctx: 2)
    dag.add_task("c", lambda ctx: sorted(ctx._upstream), deps=["a"])
    dag.add_task("d", lambda ctx: sorted(ctx._upstream), deps=["a", "b"])
    run_dag_run(dag, D, store)
    assert store.results("x", D)["c"] == ["a"]
    assert store.results("x", D)["d"] == ["a", "b"]


def test_retries_then_success_with_backoff(store):
    def flaky(ctx):
        if ctx.attempt < 3:
            raise ConnectionError("down")
        return "ok"

    dag = DAG("x")
    dag.add_task("a", flaky, retries=3, retry_delay=1, backoff=2)
    delays = []
    rep = run_dag_run(dag, D, store, sleep=delays.append)
    assert rep.state == "success" and rep.attempts["a"] == 3
    assert delays == [1, 2]
    assert store.task_info("x", D)["a"]["attempts"] == 3


def test_backoff_delays_are_passed_to_sleep(store):
    delays = []

    dag = DAG("x")
    dag.add_task("a", boom, retries=3, retry_delay=1, backoff=2)
    rep = run_dag_run(dag, D, store, sleep=delays.append)
    assert delays == [1, 2, 4]  # no sleep after the final failure
    assert rep.states["a"] == "failed" and rep.attempts["a"] == 4
    assert "RuntimeError: boom" in store.task_info("x", D)["a"]["error"]


def test_failure_propagates_as_upstream_failed(store):
    dag = DAG("x")
    dag.add_task("a", boom)
    dag.add_task("b", ok, deps=["a"])
    dag.add_task("c", ok, deps=["b"])
    dag.add_task("indep", ok)
    rep = run_dag_run(dag, D, store)
    assert rep.state == "failed"
    assert rep.states == {"a": "failed", "indep": "success",
                          "b": "upstream_failed", "c": "upstream_failed"}


def test_skip_propagates_through_all_success(store):
    def skip(ctx):
        raise SkipTask()

    dag = DAG("x")
    dag.add_task("a", skip)
    dag.add_task("b", ok, deps=["a"])
    rep = run_dag_run(dag, D, store)
    assert rep.states == {"a": "skipped", "b": "skipped"}
    assert rep.state == "success"  # skipping is not a failure


def test_trigger_rules_end_to_end(store):
    dag = DAG("x")
    dag.add_task("a", boom)
    dag.add_task("ok", ok)
    dag.add_task("on_fail", ok, deps=["a", "ok"], trigger_rule="one_failed")
    dag.add_task("on_fail_skipped", ok, deps=["ok"], trigger_rule="one_failed")
    dag.add_task("cleanup", ok, deps=["a"], trigger_rule="all_done")
    dag.add_task("strict", ok, deps=["a"], trigger_rule="none_failed")
    rep = run_dag_run(dag, D, store)
    assert rep.states["on_fail"] == "success"
    assert rep.states["on_fail_skipped"] == "skipped"
    assert rep.states["cleanup"] == "success"
    assert rep.states["strict"] == "upstream_failed"


def test_decide_table():
    t = lambda rule: Task("t", ok, ("u",), trigger_rule=rule)
    assert decide(t("all_success"), ["running"]) is None
    assert decide(t("all_success"), ["success", "skipped"]) == "skipped"
    assert decide(t("all_success"), ["success", "failed"]) == "upstream_failed"
    assert decide(t("none_failed"), ["success", "skipped"]) == "run"
    assert decide(t("all_done"), ["failed", "skipped"]) == "run"
    assert decide(t("one_failed"), ["upstream_failed"]) == "run"
    assert decide(t("all_success"), []) == "run"


def test_independent_tasks_really_run_in_parallel(store):
    barrier = threading.Barrier(3, timeout=5)

    def meet(ctx):
        barrier.wait()  # deadlocks/raises unless all 3 run concurrently
        return 1

    dag = DAG("x")
    for n in "abc":
        dag.add_task(n, meet)
    assert run_dag_run(dag, D, store, max_workers=3).state == "success"


def test_max_workers_one_serializes(store):
    active, peak, lock = 0, 0, threading.Lock()

    def work(ctx):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.02)
        with lock:
            active -= 1

    dag = DAG("x")
    for n in "abcd":
        dag.add_task(n, work)
    run_dag_run(dag, D, store, max_workers=1)
    assert peak == 1


def test_resume_only_reruns_unsuccessful_tasks(store):
    calls = {"a": 0, "b": 0}
    fail_b = {"on": True}

    def a(ctx):
        calls["a"] += 1
        return "A"

    def b(ctx):
        calls["b"] += 1
        if fail_b["on"]:
            raise RuntimeError("first time")
        return ctx.pull("a") + "B"

    dag = DAG("x")
    dag.add_task("a", a)
    dag.add_task("b", b, deps=["a"])
    assert run_dag_run(dag, D, store).state == "failed"
    fail_b["on"] = False
    rep = run_dag_run(dag, D, store)
    assert rep.state == "success"
    assert calls == {"a": 1, "b": 2}  # a was NOT recomputed
    assert store.results("x", D)["b"] == "AB"


def test_cyclic_dag_is_rejected_before_running(store):
    import pytest
    from orchestrator import DAGError
    dag = DAG("x")
    dag.add_task("a", ok, deps=["b"])
    dag.add_task("b", ok, deps=["a"])
    with pytest.raises(DAGError):
        run_dag_run(dag, D, store)
    assert store.run_state("x", D) is None


def test_events_respect_dependency_order(store):
    dag = DAG("x")
    dag.add_task("a", ok)
    dag.add_task("b", ok, deps=["a"])
    dag.add_task("c", ok, deps=["b"])
    rep = run_dag_run(dag, D, store)
    assert rep.events == ["a:success", "b:success", "c:success"]
