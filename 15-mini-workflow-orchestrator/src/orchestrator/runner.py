"""Executes one DAG run: dependency resolution, parallelism, retries, trigger rules."""
from __future__ import annotations

import time
import traceback
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from datetime import date
from typing import Callable

from .dag import DAG, Context, SkipTask, Task
from .state import (FAILED, SKIPPED, SUCCESS, TERMINAL, UPSTREAM_FAILED, StateStore)

BAD = {FAILED, UPSTREAM_FAILED}


def decide(task: Task, dep_states: list[str | None]) -> str | None:
    """Pure scheduling decision for one task.

    Returns None (wait: some upstream is not finished), "run", or the terminal
    state the task must take without running (SKIPPED / UPSTREAM_FAILED).
    """
    if any(s not in TERMINAL for s in dep_states):
        return None
    if not dep_states:
        return "run"
    failed = any(s in BAD for s in dep_states)
    rule = task.trigger_rule
    if rule == "all_done":
        return "run"
    if rule == "one_failed":
        return "run" if failed else SKIPPED
    if rule == "none_failed":
        return UPSTREAM_FAILED if failed else "run"
    # all_success (default)
    if failed:
        return UPSTREAM_FAILED
    return "run" if all(s == SUCCESS for s in dep_states) else SKIPPED


def execute_task(dag: DAG, task: Task, d: date, upstream: dict,
                 sleep: Callable[[float], None]) -> tuple[str, object, int, str | None]:
    """Run a task with retries + exponential backoff. Returns (state, result, attempts, error)."""
    max_attempts = task.retries + 1
    error = None
    for attempt in range(1, max_attempts + 1):
        ctx = Context(dag.name, d, task.id, attempt, upstream)
        try:
            return SUCCESS, task.fn(ctx), attempt, None
        except SkipTask:
            return SKIPPED, None, attempt, None
        except Exception as exc:  # noqa: BLE001 - a task may raise anything
            error = f"{type(exc).__name__}: {exc}"
            if attempt < max_attempts:
                sleep(task.delay_for(attempt))
            else:
                error += "\n" + traceback.format_exc(limit=3)
    return FAILED, None, max_attempts, error


@dataclass
class RunReport:
    dag: str
    logical_date: date
    state: str
    states: dict[str, str]
    attempts: dict[str, int]
    events: list[str] = field(default_factory=list)  # completion order

    def summary(self) -> str:
        lines = [f"run {self.dag} @ {self.logical_date}: {self.state.upper()}"]
        for tid, st in self.states.items():
            n = self.attempts.get(tid, 0)
            lines.append(f"  {tid:<18} {st:<16} attempts={n}")
        return "\n".join(lines)


def run_dag_run(dag: DAG, logical_date: date, store: StateStore, *, max_workers: int = 4,
                sleep: Callable[[float], None] = time.sleep) -> RunReport:
    """Run (or resume) one DAG run for `logical_date`.

    Idempotent: tasks already successful in the store are not executed again;
    failed / skipped ones are reset and retried. This is what makes re-running a
    partially failed day safe.
    """
    dag.validate()
    store.reset_unsuccessful(dag.name, logical_date)
    store.set_run(dag.name, logical_date, "running")
    states = store.task_states(dag.name, logical_date)
    attempts: dict[str, int] = {tid: i["attempts"] for tid, i in
                                store.task_info(dag.name, logical_date).items()}
    events: list[str] = []
    order = dag.topological_order()
    pending = [t for t in order if t not in states]
    running: dict[Future, str] = {}

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        while pending or running:
            progressed = False
            for tid in list(pending):
                task = dag.tasks[tid]
                verdict = decide(task, [states.get(d) for d in task.deps])
                if verdict is None:
                    continue
                pending.remove(tid)
                progressed = True
                if verdict == "run":
                    upstream = store.results(dag.name, logical_date)
                    upstream = {k: v for k, v in upstream.items() if k in task.deps}
                    states[tid] = "running"
                    fut = pool.submit(execute_task, dag, task, logical_date, upstream, sleep)
                    running[fut] = tid
                else:
                    states[tid] = verdict
                    store.set_task(dag.name, logical_date, tid, verdict)
                    events.append(f"{tid}:{verdict}")
            if running:
                done, _ = wait(list(running), return_when=FIRST_COMPLETED)
                for fut in done:
                    tid = running.pop(fut)
                    state, result, n, error = fut.result()
                    states[tid], attempts[tid] = state, n
                    store.set_task(dag.name, logical_date, tid, state,
                                   attempts=n, result=result, error=error)
                    events.append(f"{tid}:{state}")
            elif not progressed:
                break  # defensive: nothing runnable and nothing running

    final = FAILED if any(s in BAD for s in states.values()) else SUCCESS
    store.set_run(dag.name, logical_date, final)
    ordered = {t: states.get(t, "pending") for t in order}
    return RunReport(dag.name, logical_date, final, ordered, attempts, events)
