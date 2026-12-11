"""Orchestrates one incremental run: ingest -> rebuild affected keys -> quality gate."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb

from .ingest import ingest_directory
from .quality import assert_quality
from .scd2 import rebuild_keys


@dataclass
class RunStats:
    files: int
    events_new: int
    rejected: int
    keys_rebuilt: int
    versions_written: int


def run_incremental(con: duckdb.DuckDBPyConnection, landing: Path,
                    enforce_quality: bool = True) -> RunStats:
    ing = ingest_directory(con, landing)
    versions = rebuild_keys(con, ing.affected_keys)
    if enforce_quality:
        assert_quality(con)
    return RunStats(ing.files, ing.events_new, ing.rejected, len(ing.affected_keys), versions)
