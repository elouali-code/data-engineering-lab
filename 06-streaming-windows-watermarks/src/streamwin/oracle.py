"""Batch ground truth: aggregate ALL events by event time, ignoring arrival order.

A correct streaming job converges to this answer as allowed lateness grows.
"""
from __future__ import annotations

from .aggregate import Acc
from .engine import Result
from .events import Event
from .windows import Session


def batch_truth(events: list[Event], assigner) -> dict[tuple, dict]:
    if isinstance(assigner, Session):
        return _batch_sessions(events, assigner)
    out: dict[tuple, Acc] = {}
    for ev in events:
        for w in assigner.assign(ev.ts):
            out.setdefault((ev.key, w[0], w[1]), Acc()).add(ev.value)
    return {k: a.result() for k, a in out.items()}


def _batch_sessions(events: list[Event], assigner: Session) -> dict[tuple, dict]:
    by_key: dict[str, list[Event]] = {}
    for ev in events:
        by_key.setdefault(ev.key, []).append(ev)
    out: dict[tuple, dict] = {}
    for key, evs in by_key.items():
        evs.sort(key=lambda e: e.ts)
        cur: list | None = None
        for ev in evs:
            if cur and ev.ts < cur[1]:
                cur[1] = max(cur[1], ev.ts + assigner.gap)
                cur[2].add(ev.value)
            else:
                if cur:
                    out[(key, cur[0], cur[1])] = cur[2].result()
                acc = Acc()
                acc.add(ev.value)
                cur = [ev.ts, ev.ts + assigner.gap, acc]
        if cur:
            out[(key, cur[0], cur[1])] = cur[2].result()
    return out


def final_view(results: list[Result]) -> dict[tuple, dict]:
    """Latest pane per window = what a downstream upsert table would hold."""
    return {(r.key, r.start, r.end): r.stats for r in results}


def compare(results: list[Result], truth: dict[tuple, dict]) -> dict[str, float]:
    view = final_view(results)
    exact = sum(1 for k, v in truth.items() if view.get(k) == v)
    return {
        "windows_true": len(truth),
        "windows_exact": exact,
        "exact_ratio": round(exact / len(truth), 4) if truth else 1.0,
    }
