"""Schedules, catch-up and backfill on top of run_dag_run."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Callable

from .dag import DAG
from .runner import RunReport, run_dag_run
from .state import SUCCESS, StateStore

PRESETS = {"@daily": 1, "@weekly": 7}


@dataclass(frozen=True)
class Schedule:
    """Date-granular schedule: one logical date every `step_days`, from `start`."""

    start: date
    step_days: int = 1

    @classmethod
    def parse(cls, start: date, expr: str) -> "Schedule":
        if expr in PRESETS:
            return cls(start, PRESETS[expr])
        if expr.startswith("every ") and expr.endswith("d") and expr[6:-1].isdigit():
            n = int(expr[6:-1])
            if n > 0:
                return cls(start, n)
        raise ValueError(f"unsupported schedule: {expr!r} (use @daily, @weekly or 'every Nd')")

    def dates_between(self, first: date, last: date) -> list[date]:
        """Logical dates on the schedule grid inside [first, last]."""
        out, d = [], self.start
        while d <= last:
            if d >= first:
                out.append(d)
            d += timedelta(days=self.step_days)
        return out


def due_dates(schedule: Schedule, today: date) -> list[date]:
    """Runs whose data interval has fully elapsed.

    Like Airflow, the run for logical date D covers [D, D + step) and only
    fires once that interval is over, i.e. D + step <= today.
    """
    cutoff = today - timedelta(days=schedule.step_days)
    return schedule.dates_between(schedule.start, cutoff)


@dataclass
class BackfillReport:
    outcomes: list[tuple[date, str]]  # (date, ran_success|ran_failed|already_done|blocked)

    def count(self, outcome: str) -> int:
        return sum(1 for _, o in self.outcomes if o == outcome)


def backfill(dag: DAG, schedule: Schedule, store: StateStore, start: date, end: date, *,
             max_workers: int = 4, sleep: Callable[[float], None] | None = None,
             on_run: Callable[[RunReport], None] | None = None) -> BackfillReport:
    """Run every missing logical date in [start, end], oldest first.

    * Dates whose run already succeeded are left alone (idempotent).
    * With dag.depends_on_past, a failed run blocks all later dates.
    """
    kwargs = {"max_workers": max_workers}
    if sleep is not None:
        kwargs["sleep"] = sleep
    outcomes: list[tuple[date, str]] = []
    blocked = False
    prev: date | None = None
    for d in schedule.dates_between(start, end):
        if blocked:
            outcomes.append((d, "blocked"))
            continue
        if dag.depends_on_past and prev is not None and store.run_state(dag.name, prev) != SUCCESS:
            blocked = True
            outcomes.append((d, "blocked"))
            continue
        if store.run_state(dag.name, d) == SUCCESS:
            outcomes.append((d, "already_done"))
        else:
            report = run_dag_run(dag, d, store, **kwargs)
            if on_run:
                on_run(report)
            outcomes.append((d, "ran_success" if report.state == SUCCESS else "ran_failed"))
        prev = d
    return BackfillReport(outcomes)
