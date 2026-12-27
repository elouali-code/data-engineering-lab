"""Error budget and burn-rate arithmetic.

burn rate = observed error ratio / allowed error ratio (1 - target).
A burn rate of 1 consumes exactly the whole budget over the SLO period;
a burn rate of 14.4 consumes 2% of a 30-day budget in one hour.
"""
from __future__ import annotations

from .models import SLO
from .sli import sli
from .tsdb import TSDB


def burn_rate(db: TSDB, slo: SLO, window: int, now: int) -> float:
    ratio = sli(db, slo, max(0, now - window), now)
    return ratio.error_ratio / slo.error_budget


def budget_remaining(db: TSDB, slo: SLO, now: int) -> float:
    """Fraction of the error budget left over the trailing SLO period.

    1.0 = untouched, 0.0 = exhausted, negative = SLO violated.
    """
    ratio = sli(db, slo, max(0, now - slo.period), now)
    return 1.0 - ratio.error_ratio / slo.error_budget


def budget_consumed_fraction(burn: float, window: int, period: int) -> float:
    """Share of the whole budget burnt by running at ``burn`` for ``window``."""
    return burn * window / period


def time_to_exhaustion(burn: float, period: int) -> float:
    """Seconds until a fresh budget is gone at a constant burn rate."""
    return float("inf") if burn <= 0 else period / burn
