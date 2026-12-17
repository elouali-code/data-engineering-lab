"""Window assigners. A window is a half-open interval [start, end)."""
from __future__ import annotations

import math
from dataclasses import dataclass

Window = tuple[float, float]


@dataclass(frozen=True)
class Tumbling:
    """Fixed-size, non-overlapping windows."""

    size: float

    def assign(self, ts: float) -> list[Window]:
        start = math.floor(ts / self.size) * self.size
        return [(start, start + self.size)]


@dataclass(frozen=True)
class Sliding:
    """Fixed-size windows that overlap; every `slide` seconds a new one starts.

    One event belongs to size/slide windows.
    """

    size: float
    slide: float

    def __post_init__(self) -> None:
        if self.slide <= 0 or self.size <= 0 or self.slide > self.size:
            raise ValueError("require 0 < slide <= size")

    def assign(self, ts: float) -> list[Window]:
        last_start = math.floor(ts / self.slide) * self.slide
        out: list[Window] = []
        start = last_start
        while start > ts - self.size:
            out.append((start, start + self.size))
            start -= self.slide
        return sorted(out)


@dataclass(frozen=True)
class Session:
    """Gap-based windows per key: a session ends after `gap` seconds of silence.

    Sessions are *merging*: the engine handles them specially, because a late
    event can bridge two sessions into one.
    """

    gap: float

    def initial(self, ts: float) -> Window:
        return (ts, ts + self.gap)
