"""CDC event model: what a change-log record looks like and how we validate it.

The shape mimics a Debezium-style envelope, flattened for simplicity:
every event carries the *after image* of the row (full row, not a diff),
an operation code, the source commit timestamp and a monotonically
increasing log position (``offset``) used as a tie-breaker.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator

OPS = {"I", "U", "D"}  # insert, update, delete
ATTRIBUTES = ("name", "email", "city", "tier")


class InvalidEvent(ValueError):
    """Raised when a CDC record violates the contract."""


@dataclass(frozen=True)
class ChangeEvent:
    event_id: str          # globally unique id -> idempotency key
    customer_id: int       # business key
    op: str                # I / U / D
    event_ts: datetime     # commit time at the source (business time)
    offset: int            # position in the source log (tie-breaker)
    name: str | None = None
    email: str | None = None
    city: str | None = None
    tier: str | None = None

    def validate(self) -> "ChangeEvent":
        if self.op not in OPS:
            raise InvalidEvent(f"{self.event_id}: unknown op {self.op!r}")
        if not self.event_id:
            raise InvalidEvent("empty event_id")
        if self.op in ("I", "U") and not self.name:
            raise InvalidEvent(f"{self.event_id}: {self.op} event without name")
        return self

    def to_json(self) -> str:
        d = asdict(self)
        d["event_ts"] = self.event_ts.isoformat()
        return json.dumps(d, sort_keys=True)

    @staticmethod
    def from_json(line: str) -> "ChangeEvent":
        d = json.loads(line)
        d["event_ts"] = datetime.fromisoformat(d["event_ts"])
        try:
            return ChangeEvent(**d).validate()
        except TypeError as exc:  # unexpected / missing fields
            raise InvalidEvent(str(exc)) from exc


def write_batch(path: Path, events: Iterable[ChangeEvent]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("w") as fh:
        for e in events:
            fh.write(e.to_json() + "\n")
            n += 1
    return n


def read_batch(path: Path) -> Iterator[ChangeEvent]:
    with path.open() as fh:
        for line in fh:
            if line.strip():
                yield ChangeEvent.from_json(line)
