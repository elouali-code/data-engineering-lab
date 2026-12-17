"""Mergeable accumulator (needed so session windows can be merged)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Acc:
    count: int = 0
    total: float = 0.0
    minimum: float = float("inf")
    maximum: float = float("-inf")

    def add(self, value: float) -> None:
        self.count += 1
        self.total += value
        self.minimum = min(self.minimum, value)
        self.maximum = max(self.maximum, value)

    def merge(self, other: "Acc") -> "Acc":
        return Acc(
            self.count + other.count,
            self.total + other.total,
            min(self.minimum, other.minimum),
            max(self.maximum, other.maximum),
        )

    def result(self) -> dict[str, float]:
        mean = self.total / self.count if self.count else 0.0
        return {
            "count": self.count,
            "sum": round(self.total, 4),
            "mean": round(mean, 4),
            "min": self.minimum,
            "max": self.maximum,
        }
