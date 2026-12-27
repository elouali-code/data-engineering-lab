"""Service level indicators computed from raw counters."""
from __future__ import annotations

from dataclasses import dataclass

from .models import SLO
from .tsdb import TSDB


@dataclass(frozen=True)
class Ratio:
    good: float
    total: float

    @property
    def bad(self) -> float:
        return self.total - self.good

    @property
    def error_ratio(self) -> float:
        """Fraction of bad events; 0 when there was no traffic (no data != outage)."""
        return self.bad / self.total if self.total > 0 else 0.0


def availability(db: TSDB, start: int, end: int) -> Ratio:
    """Good = non-5xx responses."""
    total = db.increase_sum("http_requests_total", start, end)
    bad = db.increase_sum("http_requests_total", start, end, code="500")
    return Ratio(good=total - bad, total=total)


def latency(db: TSDB, start: int, end: int, threshold: float) -> Ratio:
    """Good = requests that completed within ``threshold`` seconds.

    Histogram buckets are cumulative, so the ``le=threshold`` bucket already
    counts every request at or under the bound.
    """
    total = db.increase_sum("http_request_duration_seconds_count", start, end)
    good = db.increase_sum(
        "http_request_duration_seconds_bucket", start, end, le=str(threshold))
    return Ratio(good=good, total=total)


def sli(db: TSDB, slo: SLO, start: int, end: int) -> Ratio:
    if slo.latency_threshold is not None:
        return latency(db, start, end, slo.latency_threshold)
    return availability(db, start, end)
