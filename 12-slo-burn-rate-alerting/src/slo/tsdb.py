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

    def ingest(self, scrape: Scrape) -> None:
        for key, value in scrape.samples.items():
            ts_list = self._ts[key]
            if ts_list and scrape.ts <= ts_list[-1]:
                raise ValueError("samples must be ingested in increasing time order")
            ts_list.append(scrape.ts)
            self._val[key].append(value)

    def series(self, name: str, **match: str) -> list[SeriesKey]:
        """All series of ``name`` whose labels include every ``match`` pair."""
        return [
            k for k in self._ts
            if k.name == name and all(k.label(a) == b for a, b in match.items())
        ]

    def increase(self, key: SeriesKey, start: int, end: int) -> float:
        """Counter increase over the window ``(start, end]``.

        Uses the last sample at-or-before ``start`` as the baseline (or 0 when
        the series did not exist yet) and adds the value after every reset.
        """
        ts, vals = self._ts.get(key, []), self._val.get(key, [])
        if not ts or end <= start:
            return 0.0
        lo = bisect.bisect_right(ts, start)       # first sample inside window
        hi = bisect.bisect_right(ts, end)         # one past last sample inside
        if hi <= lo:
            return 0.0
        prev = vals[lo - 1] if lo > 0 else 0.0
        total = 0.0
        for v in vals[lo:hi]:
            total += v - prev if v >= prev else v   # reset: counter restarted at 0
            prev = v
        return total

    def increase_sum(self, name: str, start: int, end: int, **match: str) -> float:
        return sum(self.increase(k, start, end) for k in self.series(name, **match))
