"""Core data types shared by every module."""
from __future__ import annotations

from dataclasses import dataclass, field

MINUTE = 60
HOUR = 3600
DAY = 86400


@dataclass(frozen=True)
class SLO:
    """A service level objective.

    ``target`` is the fraction of *good* events required (0.999 = "three nines").
    ``period`` is the compliance window in seconds over which the error budget
    is measured.
    """

    name: str
    target: float
    period: int = 30 * DAY
    # Latency SLO only: a request is "good" if it completes within this bound.
    latency_threshold: float | None = None

    def __post_init__(self) -> None:
        if not 0.0 < self.target < 1.0:
            raise ValueError("target must be strictly between 0 and 1")

    @property
    def error_budget(self) -> float:
        """Allowed fraction of bad events (1 - target)."""
        return 1.0 - self.target


@dataclass(frozen=True)
class Sample:
    """One scraped value of one time series."""

    ts: int
    value: float


@dataclass(frozen=True)
class SeriesKey:
    """Identity of a time series: metric name + sorted label pairs."""

    name: str
    labels: tuple[tuple[str, str], ...] = ()

    @staticmethod
    def of(name: str, **labels: str) -> "SeriesKey":
        return SeriesKey(name, tuple(sorted(labels.items())))

    def label(self, key: str, default: str | None = None) -> str | None:
        return dict(self.labels).get(key, default)


@dataclass
class Scrape:
    """All samples exposed by a target at one instant."""

    ts: int
    samples: dict[SeriesKey, float] = field(default_factory=dict)
