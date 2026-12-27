"""Deterministic traffic simulator producing Prometheus-style counters.

Every minute the "service" handles ~``rpm`` requests. A *scenario* is a set of
functions of time describing the error rate and the fraction of slow requests,
plus optional process restarts (counter resets). Counts use a normal
approximation of the binomial so a 10-day run stays fast.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable

from .models import DAY, HOUR, MINUTE, Scrape, SeriesKey
from .tsdb import TSDB

LATENCY_BUCKETS = (0.1, 0.3, 1.0)
BASE_ERROR_RATE = 0.0002      # 0.02% -> burn rate 0.2 against a 99.9% SLO
BASE_SLOW_RATE = 0.004        # 0.4% of requests slower than 300 ms


@dataclass
class Scenario:
    name: str
    description: str
    duration: int = 8 * DAY
    error_rate: Callable[[int], float] = lambda t: BASE_ERROR_RATE
    slow_rate: Callable[[int], float] = lambda t: BASE_SLOW_RATE
    restarts: tuple[int, ...] = ()
    rpm: int = 1000
    seed: int = 7
    extra: dict = field(default_factory=dict)


def _binom(rng: random.Random, n: int, p: float) -> int:
    if p <= 0 or n <= 0:
        return 0
    if p >= 1:
        return n
    mean, sd = n * p, (n * p * (1 - p)) ** 0.5
    return max(0, min(n, round(rng.gauss(mean, sd))))


class _Process:
    """Counters of one service process; a restart zeroes them."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.ok = 0
        self.err = 0
        self.buckets = {le: 0 for le in (*LATENCY_BUCKETS, float("inf"))}
        self.count = 0


def run(scenario: Scenario, interval: int = MINUTE) -> TSDB:
    """Simulate the scenario and scrape every ``interval`` seconds."""
    rng = random.Random(scenario.seed)
    db = TSDB()
    proc = _Process()
    restarts = set(scenario.restarts)
    for ts in range(interval, scenario.duration + 1, interval):
        if ts in restarts:
            proc.reset()
        n = max(0, round(rng.gauss(scenario.rpm, scenario.rpm ** 0.5)))
        err = _binom(rng, n, scenario.error_rate(ts))
        slow = _binom(rng, n, scenario.slow_rate(ts))
        very_slow = slow // 10
        proc.ok += n - err
        proc.err += err
        proc.count += n
        proc.buckets[0.1] += max(0, n - slow - round(0.1 * n))  # ~10% take 100-300 ms
        proc.buckets[0.3] += n - slow
        proc.buckets[1.0] += n - very_slow
        proc.buckets[float("inf")] += n
        db.ingest(_scrape(ts, proc))
    return db


def _scrape(ts: int, p: _Process) -> Scrape:
    s: dict[SeriesKey, float] = {
        SeriesKey.of("http_requests_total", code="200"): p.ok,
        SeriesKey.of("http_requests_total", code="500"): p.err,
        SeriesKey.of("http_request_duration_seconds_count"): p.count,
    }
    for le, v in p.buckets.items():
        label = "+Inf" if le == float("inf") else str(le)
        s[SeriesKey.of("http_request_duration_seconds_bucket", le=label)] = v
    return Scrape(ts, s)


# --- built-in scenarios -----------------------------------------------------

def _window(start: int, length: int, rate: float, base: float = BASE_ERROR_RATE):
    return lambda t: rate if start < t <= start + length else base


def scenarios() -> dict[str, Scenario]:
    return {
        "outage": Scenario(
            "outage", "30-minute outage with 50% errors on day 4",
            error_rate=_window(4 * DAY, 30 * MINUTE, 0.50)),
        "slow-burn": Scenario(
            "slow-burn", "0.4% errors from day 3 on: below page speed, still eats the budget",
            error_rate=lambda t: 0.004 if t > 3 * DAY else BASE_ERROR_RATE),
        "blip": Scenario(
            "blip", "2-minute spike of 20% errors: noisy but harmless",
            error_rate=_window(4 * DAY, 2 * MINUTE, 0.20)),
        "restart": Scenario(
            "restart", "healthy service restarting twice (counter resets, no errors)",
            restarts=(2 * DAY + 5 * HOUR, 5 * DAY)),
        "latency": Scenario(
            "latency", "20% of requests exceed 300 ms for 2 hours on day 4",
            slow_rate=lambda t: 0.20 if 4 * DAY < t <= 4 * DAY + 2 * HOUR else BASE_SLOW_RATE),
    }
