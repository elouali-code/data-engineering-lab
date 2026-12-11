"""Deterministic synthetic CDC feed with the nasty cases a real log has.

Produced anomalies (so the pipeline has something to defend against):
* duplicate delivery (same event re-sent in a later batch),
* late-arriving events (event_ts older than events from earlier batches),
* no-op updates (after image identical to before image),
* deletes followed by re-inserts of the same key,
* malformed records (rejected to the dead-letter table).
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta
from pathlib import Path

from .events import ChangeEvent, write_batch

CITIES = ["Toulouse", "Paris", "Lyon", "Lille", "Nantes", "Bordeaux"]
TIERS = ["bronze", "silver", "gold"]
START = datetime(2024, 1, 1)


def generate(landing: Path, n_customers: int = 40, n_batches: int = 5,
             seed: int = 7, bad_lines: bool = True) -> list[Path]:
    rng = random.Random(seed)
    state: dict[int, dict] = {}
    offset = 0
    produced: list[list[ChangeEvent]] = []
    all_events: list[ChangeEvent] = []

    def emit(cid: int, op: str, ts: datetime, attrs: dict | None) -> ChangeEvent:
        nonlocal offset
        offset += 1
        a = attrs or {}
        e = ChangeEvent(event_id=f"evt-{offset:06d}", customer_id=cid, op=op, event_ts=ts,
                        offset=offset, name=a.get("name"), email=a.get("email"),
                        city=a.get("city"), tier=a.get("tier"))
        all_events.append(e)
        return e

    for b in range(n_batches):
        day0 = START + timedelta(days=10 * b)
        batch: list[ChangeEvent] = []
        if b == 0:
            for cid in range(1, n_customers + 1):
                state[cid] = {"name": f"Customer {cid}", "email": f"c{cid}@example.com",
                              "city": rng.choice(CITIES), "tier": "bronze"}
                batch.append(emit(cid, "I", day0 + timedelta(minutes=cid), state[cid]))
        else:
            for cid in rng.sample(sorted(state), k=n_customers // 2):
                ts = day0 + timedelta(hours=rng.randint(0, 200))
                if state[cid] is None:                      # deleted earlier -> re-insert
                    state[cid] = {"name": f"Customer {cid}", "email": f"c{cid}@example.com",
                                  "city": rng.choice(CITIES), "tier": "bronze"}
                    batch.append(emit(cid, "I", ts, state[cid]))
                    continue
                roll = rng.random()
                if roll < 0.08:
                    batch.append(emit(cid, "D", ts, None)); state[cid] = None
                elif roll < 0.20:                           # no-op update
                    batch.append(emit(cid, "U", ts, state[cid]))
                else:
                    new = dict(state[cid])
                    if rng.random() < 0.5:
                        new["city"] = rng.choice(CITIES)
                    else:
                        new["tier"] = rng.choice(TIERS)
                    state[cid] = new
                    batch.append(emit(cid, "U", ts, new))
            # duplicate delivery of a few earlier events
            if len(all_events) > 10:
                batch += rng.sample(all_events[:-len(batch)], k=3)
            # late-arriving: an update committed in the *previous* period only now delivered
            live = [c for c, s in state.items() if s]
            cid = rng.choice(live)
            late_ts = START + timedelta(days=10 * (b - 1), hours=rng.randint(1, 100))
            batch.append(emit(cid, "U", late_ts, {**state[cid], "city": "LateTown"}))
        produced.append(batch)

    paths = []
    for i, batch in enumerate(produced):
        p = landing / f"cdc_{i:04d}.jsonl"
        write_batch(p, batch)
        if bad_lines and i == 1:
            with p.open("a") as fh:
                fh.write('{"event_id": "bad-1", "customer_id": 1, "op": "X", '
                         '"event_ts": "2024-01-02T00:00:00", "offset": 9999}\n')
                fh.write("not json at all\n")
        paths.append(p)
    return paths


def generate_orders(con, n_orders: int = 300, n_customers: int = 40, seed: int = 11) -> int:
    rng = random.Random(seed)
    rows = [(i, rng.randint(1, n_customers), START + timedelta(hours=rng.randint(0, 24 * 45)),
             round(rng.uniform(5, 200), 2)) for i in range(1, n_orders + 1)]
    con.execute("DELETE FROM fact_orders")
    con.executemany("INSERT INTO fact_orders VALUES (?, ?, ?, ?)", rows)
    return len(rows)
