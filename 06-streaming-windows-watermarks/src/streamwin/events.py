"""Event model and a seeded generator of realistic out-of-order streams."""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Event:
    """One record. `ts` is EVENT time (when it happened), in seconds."""

    key: str
    ts: float
    value: float
    partition: int = 0


def generate_events(
    n: int = 1000,
    keys: tuple[str, ...] = ("sensor-a", "sensor-b", "sensor-c"),
    partitions: int = 2,
    max_delay: float = 5.0,
    late_fraction: float = 0.03,
    late_delay: float = 60.0,
    rate: float = 2.0,
    seed: int = 42,
) -> list[Event]:
    """Return events in ARRIVAL order (processing order), not event-time order.

    - Each event has a network delay in [0, max_delay] (normal disorder).
    - A `late_fraction` of events gets an extra `late_delay` (stragglers that
      arrive long after the watermark has passed them).
    """
    rng = random.Random(seed)
    stamped: list[tuple[float, Event]] = []
    t = 0.0
    for _ in range(n):
        t += rng.expovariate(rate)
        delay = rng.uniform(0, max_delay)
        if rng.random() < late_fraction:
            delay += late_delay
        ev = Event(
            key=rng.choice(keys),
            ts=round(t, 3),
            value=round(rng.uniform(0, 100), 2),
            partition=rng.randrange(partitions),
        )
        stamped.append((ev.ts + delay, ev))
    stamped.sort(key=lambda p: p[0])  # arrival order
    return [e for _, e in stamped]
