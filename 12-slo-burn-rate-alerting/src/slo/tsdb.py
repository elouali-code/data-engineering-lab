"""A tiny in-memory time-series database with PromQL-style ``increase``.

Counters only ever go up, except when the process restarts and they reset to
zero. ``increase`` must compensate for resets or a restart looks like a huge
negative traffic drop (or, worse, hides errors).
"""
from __future__ import annotations

import bisect
from collections import defaultdict

from .models import Scrape, SeriesKey


class TSDB:
    def __init__(self) -> None:
        self._ts: dict[SeriesKey, list[int]] = defaultdict(list)
        self._val: dict[SeriesKey, list[float]] = defaultdict(list)
        # Reset-corrected cumulative counter: makes increase() O(log n).
        self._adj: dict[SeriesKey, list[float]] = defaultdict(list)

    def ingest(self, scrape: Scrape) -> None:
        for key, value in scrape.samples.items():
            ts_list = self._ts[key]
            if ts_list and scrape.ts <= ts_list[-1]:
                raise ValueError("samples must be ingested in increasing time order")
            vals, adj = self._val[key], self._adj[key]
            if not vals:
                step = value                      # baseline is 0 for a new series
            else:
                step = value - vals[-1] if value >= vals[-1] else value  # reset
            adj.append((adj[-1] if adj else 0.0) + step)
            ts_list.append(scrape.ts)
            vals.append(value)

    def series(self, name: str, **match: str) -> list[SeriesKey]:
        """All series of ``name`` whose labels include every ``match`` pair."""
        return [
            k for k in self._ts
            if k.name == name and all(k.label(a) == b for a, b in match.items())
        ]

    def increase(self, key: SeriesKey, start: int, end: int) -> float:
        """Counter increase over the window ``(start, end]``.

        Uses the last sample at-or-before ``start`` as the baseline (or 0 when
        the series did not exist yet). Resets are handled at ingest time: each
        series keeps a reset-corrected cumulative total, so a window query is a
        difference of two prefix values.
        """
        ts, adj = self._ts.get(key, []), self._adj.get(key, [])
        if not ts or end <= start:
            return 0.0
        lo = bisect.bisect_right(ts, start)       # first sample inside window
        hi = bisect.bisect_right(ts, end)         # one past last sample inside
        if hi <= lo:
            return 0.0
        return adj[hi - 1] - (adj[lo - 1] if lo > 0 else 0.0)

    def increase_sum(self, name: str, start: int, end: int, **match: str) -> float:
        return sum(self.increase(k, start, end) for k in self.series(name, **match))
