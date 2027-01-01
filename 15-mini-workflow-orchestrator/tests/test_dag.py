import pytest

from orchestrator import DAG, DAGError


def noop(ctx):
    return None


def make(edges: dict[str, list[str]]) -> DAG:
    dag = DAG("t")
    for tid, deps in edges.items():
        dag.add_task(tid, noop, deps=deps)
    return dag


def test_topological_order_respects_dependencies():
    dag = make({"a": [], "b": ["a"], "c": ["a"], "d": ["b", "c"]})
    order = dag.topological_order()
    assert order.index("a") < order.index("b") < order.index("d")
    assert order.index("c") < order.index("d")


def test_cycle_is_detected():
    dag = make({"a": ["c"], "b": ["a"], "c": ["b"], "free": []})
    with pytest.raises(DAGError, match="cycle"):
        dag.validate()


def test_unknown_dependency_and_self_dependency():
    with pytest.raises(DAGError, match="unknown"):
        make({"a": ["ghost"]}).validate()
    with pytest.raises(DAGError, match="itself"):
        make({"a": ["a"]}).validate()


def test_duplicate_id_and_bad_trigger_rule():
    dag = make({"a": []})
    with pytest.raises(DAGError, match="duplicate"):
        dag.add_task("a", noop)
    with pytest.raises(DAGError, match="trigger"):
        dag.add_task("b", noop, trigger_rule="whenever")


def test_levels_group_parallel_tasks():
    dag = make({"a": [], "b": [], "c": ["a", "b"], "d": ["c"]})
    assert [sorted(l) for l in dag.levels()] == [["a", "b"], ["c"], ["d"]]


def test_downstream_is_transitive():
    dag = make({"a": [], "b": ["a"], "c": ["b"], "x": []})
    assert dag.downstream("a") == {"b", "c"}
    assert dag.downstream("x") == set()


def test_retry_delay_is_exponential():
    dag = DAG("t")
    t = dag.add_task("a", noop, retries=3, retry_delay=2, backoff=3)
    assert [t.delay_for(n) for n in (1, 2, 3)] == [2, 6, 18]


def test_decorator_registers_task():
    dag = DAG("t")

    @dag.task(retries=1)
    def hello(ctx):
        return 1

    assert "hello" in dag.tasks and dag.tasks["hello"].retries == 1
