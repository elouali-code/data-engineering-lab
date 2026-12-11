"""Incremental, idempotent ingestion of CDC files into ``raw_events``.

Two layers of idempotency protect us from replays:
1. file-level checkpoint (``processed_files``): a file is consumed once;
2. event-level primary key (``event_id``): even if a file is re-delivered
   under another name, or events overlap between files, duplicates are
   dropped with ``ON CONFLICT DO NOTHING``.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

from .events import ChangeEvent, InvalidEvent


@dataclass
class IngestResult:
    files: int = 0
    events_read: int = 0
    events_new: int = 0
    rejected: int = 0
    affected_keys: set[int] = field(default_factory=set)


def _parse_file(path: Path) -> tuple[list[ChangeEvent], list[tuple[str, str]]]:
    good, bad = [], []
    with path.open() as fh:
        for line in fh:
            if not line.strip():
                continue
            try:
                good.append(ChangeEvent.from_json(line))
            except (InvalidEvent, json.JSONDecodeError, ValueError) as exc:
                bad.append((line.strip(), str(exc)))
    return good, bad


def ingest_file(con: duckdb.DuckDBPyConnection, path: Path) -> IngestResult:
    res = IngestResult()
    already = con.execute(
        "SELECT 1 FROM processed_files WHERE file_name = ?", [path.name]
    ).fetchone()
    if already:
        return res  # checkpoint hit: skip

    good, bad = _parse_file(path)
    for raw, reason in bad:
        con.execute("INSERT INTO rejected_events VALUES (?, ?, ?)", [path.name, raw, reason])

    before = {r[0] for r in con.execute("SELECT event_id FROM raw_events").fetchall()}
    new_events = []
    seen = set(before)
    for e in good:  # also dedupe inside the file itself
        if e.event_id not in seen:
            seen.add(e.event_id)
            new_events.append(e)

    con.execute("BEGIN")
    try:
        for e in new_events:
            con.execute(
                """INSERT INTO raw_events
                   (event_id, customer_id, op, event_ts, "offset", name, email, city, tier, source_file)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING""",
                [e.event_id, e.customer_id, e.op, e.event_ts, e.offset,
                 e.name, e.email, e.city, e.tier, path.name],
            )
        con.execute(
            "INSERT INTO processed_files (file_name, n_events, n_new) VALUES (?, ?, ?)",
            [path.name, len(good), len(new_events)],
        )
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise

    res.files = 1
    res.events_read = len(good)
    res.events_new = len(new_events)
    res.rejected = len(bad)
    res.affected_keys = {e.customer_id for e in new_events}
    return res


def ingest_directory(con: duckdb.DuckDBPyConnection, landing: Path) -> IngestResult:
    total = IngestResult()
    for path in sorted(landing.glob("*.jsonl")):  # file names sort chronologically
        r = ingest_file(con, path)
        total.files += r.files
        total.events_read += r.events_read
        total.events_new += r.events_new
        total.rejected += r.rejected
        total.affected_keys |= r.affected_keys
    return total
