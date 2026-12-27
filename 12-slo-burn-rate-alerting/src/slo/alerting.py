"""Multi-window, multi-burn-rate alerts (Google SRE Workbook, chapter 5).

An alert fires only when the burn rate exceeds the threshold over BOTH a long
window (it matters: enough budget is really gone) and a short window (it is
still happening: no paging for an incident that already ended). When the
problem stops, the short window recovers quickly and the alert resolves.
"""
from __future__ import annotations

from dataclasses import dataclass

from .burn import burn_rate
from .models import HOUR, DAY, MINUTE, SLO
from .tsdb import TSDB


@dataclass(frozen=True)
class Rule:
    name: str
    severity: str            # "page" or "ticket"
    long_window: int
    short_window: int
    threshold: float

    def __post_init__(self) -> None:
        if self.threshold <= 0:
            raise ValueError(f"{self.name}: threshold must be positive")
        if self.short_window <= 0 or self.short_window >= self.long_window:
            raise ValueError(f"{self.name}: need 0 < short_window < long_window")
        if self.severity not in ("page", "ticket"):
            raise ValueError(f"{self.name}: severity must be page or ticket")


# 2% of a 30d budget in 1h; 5% in 6h; 10% in 3d (budget share = burn*window/period).
DEFAULT_RULES = (
    Rule("fast-burn", "page", 1 * HOUR, 5 * MINUTE, 14.4),
    Rule("medium-burn", "page", 6 * HOUR, 30 * MINUTE, 6.0),
    Rule("slow-burn", "ticket", 3 * DAY, 6 * HOUR, 1.0),
)


@dataclass
class Alert:
    rule: Rule
    fired_at: int
    resolved_at: int | None = None
    peak_burn: float = 0.0


def evaluate(db: TSDB, slo: SLO, rules: tuple[Rule, ...], now: int) -> dict[str, tuple[bool, float, float]]:
    """Evaluate every rule at ``now`` -> {rule: (firing, long_burn, short_burn)}."""
    out = {}
    for r in rules:
        long_b = burn_rate(db, slo, r.long_window, now)
        short_b = burn_rate(db, slo, r.short_window, now)
        out[r.name] = (long_b >= r.threshold and short_b >= r.threshold, long_b, short_b)
    return out


def replay(db: TSDB, slo: SLO, rules: tuple[Rule, ...], start: int, end: int,
           step: int = MINUTE) -> list[Alert]:
    """Evaluate the rules every ``step`` seconds and return the alert timeline."""
    open_alerts: dict[str, Alert] = {}
    history: list[Alert] = []
    for now in range(start, end + 1, step):
        for name, (firing, long_b, _short_b) in evaluate(db, slo, rules, now).items():
            rule = next(r for r in rules if r.name == name)
            current = open_alerts.get(name)
            if firing and current is None:
                current = Alert(rule, fired_at=now)
                open_alerts[name] = current
                history.append(current)
            if current is not None:
                current.peak_burn = max(current.peak_burn, long_b)
                if not firing:
                    current.resolved_at = now
                    del open_alerts[name]
    return history


def detection_time(rule: Rule, error_rate: float, slo: SLO) -> float:
    """Analytical time to fire for a constant error rate starting from a clean state.

    The long window ratio grows linearly: error_rate * t / long_window, so it
    crosses ``threshold * budget`` at t = threshold * budget * long / error_rate.
    Returns inf when the error rate can never reach the threshold.
    """
    if error_rate / slo.error_budget < rule.threshold:
        return float("inf")
    return rule.threshold * slo.error_budget * rule.long_window / error_rate
