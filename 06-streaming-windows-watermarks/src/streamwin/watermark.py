"""Watermarks: the engine's estimate of 'event time has progressed to T'."""
from __future__ import annotations

NEG_INF = float("-inf")
POS_INF = float("inf")


class BoundedOutOfOrderness:
    """watermark = max_event_ts_seen - max_out_of_orderness.

    Promise: no more events with ts <= watermark are expected. Events that break
    the promise are *late*.
    """

    def __init__(self, bound: float) -> None:
        self.bound = bound
        self.max_ts = NEG_INF

    def observe(self, ts: float) -> float:
        self.max_ts = max(self.max_ts, ts)
        return self.current()

    def current(self) -> float:
        return NEG_INF if self.max_ts == NEG_INF else self.max_ts - self.bound


class PartitionedWatermark:
    """Global watermark = MIN over active partitions (the slowest one rules).

    A partition that stops producing would freeze the watermark forever, so it
    can be marked idle and is then ignored.
    """

    def __init__(self, bound: float) -> None:
        self.bound = bound
        self._parts: dict[int, BoundedOutOfOrderness] = {}
        self._idle: set[int] = set()

    def observe(self, partition: int, ts: float) -> float:
        wm = self._parts.setdefault(partition, BoundedOutOfOrderness(self.bound))
        wm.observe(ts)
        self._idle.discard(partition)
        return self.current()

    def mark_idle(self, partition: int) -> None:
        self._idle.add(partition)

    def current(self) -> float:
        active = [w.current() for p, w in self._parts.items() if p not in self._idle]
        return min(active) if active else NEG_INF
