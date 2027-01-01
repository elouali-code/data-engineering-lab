"""DAG definition: tasks, dependencies, validation and topological ordering."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable

# How a task reacts to the final states of its upstream tasks.
TRIGGER_RULES = ("all_success", "all_done", "one_failed", "none_failed")


class DAGError(ValueError):
    """Raised for an invalid DAG (cycle, unknown dependency, duplicate id...)."""


class SkipTask(Exception):
    """Raise inside a task to mark it as skipped (not failed)."""


@dataclass
class Context:
    """What a task function receives at execution time."""

    dag_name: str
    logical_date: date
    task_id: str
    attempt: int
    _upstream: dict[str, Any] = field(default_factory=dict, repr=False)

    def pull(self, task_id: str, default: Any = None) -> Any:
        """Read the return value of an upstream task (an 'XCom')."""
        return self._upstream.get(task_id, default)


@dataclass
class Task:
    id: str
    fn: Callable[[Context], Any]
    deps: tuple[str, ...] = ()
    retries: int = 0
    retry_delay: float = 1.0  # seconds before the first retry
    backoff: float = 2.0  # multiplier applied to the delay at each retry
    trigger_rule: str = "all_success"

    def delay_for(self, failed_attempt: int) -> float:
        """Delay to wait after the Nth failed attempt (1-based)."""
        return self.retry_delay * (self.backoff ** (failed_attempt - 1))


class DAG:
    def __init__(self, name: str, depends_on_past: bool = False):
        self.name = name
        self.depends_on_past = depends_on_past
        self.tasks: dict[str, Task] = {}

    # ---- building -------------------------------------------------------
    def add_task(self, task_id: str, fn: Callable[[Context], Any], *,
                 deps: list[str] | tuple[str, ...] = (), retries: int = 0,
                 retry_delay: float = 1.0, backoff: float = 2.0,
                 trigger_rule: str = "all_success") -> Task:
        if task_id in self.tasks:
            raise DAGError(f"duplicate task id: {task_id}")
        if trigger_rule not in TRIGGER_RULES:
            raise DAGError(f"unknown trigger rule: {trigger_rule}")
        if retries < 0:
            raise DAGError("retries must be >= 0")
        task = Task(task_id, fn, tuple(deps), retries, retry_delay, backoff, trigger_rule)
        self.tasks[task_id] = task
        return task

    def task(self, task_id: str | None = None, **kwargs):
        """Decorator form of add_task."""
        def deco(fn):
            self.add_task(task_id or fn.__name__, fn, **kwargs)
            return fn
        return deco

    # ---- analysis -------------------------------------------------------
    def validate(self) -> None:
        for t in self.tasks.values():
            for d in t.deps:
                if d not in self.tasks:
                    raise DAGError(f"task '{t.id}' depends on unknown task '{d}'")
                if d == t.id:
                    raise DAGError(f"task '{t.id}' depends on itself")
        self.topological_order()  # raises on cycles

    def topological_order(self) -> list[str]:
        """Kahn's algorithm; deterministic (ties broken by insertion order)."""
        indeg = {tid: len(set(t.deps)) for tid, t in self.tasks.items()}
        children = self.children()
        queue = [tid for tid, n in indeg.items() if n == 0]
        order: list[str] = []
        while queue:
            tid = queue.pop(0)
            order.append(tid)
            for c in children[tid]:
                indeg[c] -= 1
                if indeg[c] == 0:
                    queue.append(c)
        if len(order) != len(self.tasks):
            stuck = sorted(set(self.tasks) - set(order))
            raise DAGError(f"cycle detected among tasks: {stuck}")
        return order

    def children(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {tid: [] for tid in self.tasks}
        for t in self.tasks.values():
            for d in dict.fromkeys(t.deps):
                if d in out:
                    out[d].append(t.id)
        return out

    def levels(self) -> list[list[str]]:
        """Group tasks by longest-path depth (tasks in a level can run in parallel)."""
        depth: dict[str, int] = {}
        for tid in self.topological_order():
            deps = self.tasks[tid].deps
            depth[tid] = 1 + max((depth[d] for d in deps), default=-1)
        out: list[list[str]] = [[] for _ in range(max(depth.values(), default=-1) + 1)]
        for tid, d in depth.items():
            out[d].append(tid)
        return out

    def downstream(self, task_id: str) -> set[str]:
        children, seen, stack = self.children(), set(), [task_id]
        while stack:
            for c in children[stack.pop()]:
                if c not in seen:
                    seen.add(c)
                    stack.append(c)
        return seen

    def render(self) -> str:
        """ASCII rendering, one line per task grouped by level."""
        lines = [f"DAG {self.name}"]
        for i, level in enumerate(self.levels()):
            for tid in level:
                t = self.tasks[tid]
                ups = ", ".join(t.deps) if t.deps else "-"
                extra = []
                if t.retries:
                    extra.append(f"retries={t.retries}")
                if t.trigger_rule != "all_success":
                    extra.append(t.trigger_rule)
                suffix = f"  [{' '.join(extra)}]" if extra else ""
                lines.append(f"  L{i} {tid:<18} <- {ups}{suffix}")
        return "\n".join(lines)
