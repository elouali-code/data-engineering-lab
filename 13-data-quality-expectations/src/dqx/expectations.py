"""Expectation = a named, column-level check that returns a boolean 'failing rows' mask.

Design: every check computes a boolean Series (True = row violates the rule).
That single idea gives us failure counts, failure rates, and sample bad rows for free.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import pandas as pd

SEVERITIES = ("error", "warn")


@dataclass
class Result:
    name: str
    column: str
    severity: str
    total: int
    failed: int
    sample_index: list = field(default_factory=list)

    @property
    def failure_rate(self) -> float:
        return self.failed / self.total if self.total else 0.0

    @property
    def passed(self) -> bool:
        return self.failed == 0


@dataclass
class Expectation:
    name: str
    column: str
    # Returns a boolean Series: True where the row VIOLATES the rule.
    violations: Callable[[pd.DataFrame], pd.Series]
    severity: str = "error"
    # Fraction of rows allowed to fail before the check is considered failed.
    mostly: float = 1.0

    def __post_init__(self):
        if self.severity not in SEVERITIES:
            raise ValueError(f"severity must be one of {SEVERITIES}")
        if not 0.0 <= self.mostly <= 1.0:
            raise ValueError("mostly must be within [0, 1]")

    def run(self, df: pd.DataFrame, sample: int = 3) -> Result:
        if self.column not in df.columns:
            # A missing column is a schema failure: count every row as failing.
            return Result(self.name, self.column, self.severity, len(df), len(df))
        bad = self.violations(df).fillna(False).astype(bool)
        failed = int(bad.sum())
        # 'mostly' tolerates a small share of bad rows (e.g. mostly=0.95).
        allowed = int((1.0 - self.mostly) * len(df))
        if failed <= allowed:
            failed_reported = 0
        else:
            failed_reported = failed
        return Result(self.name, self.column, self.severity, len(df), failed_reported,
                      list(df.index[bad][:sample]) if failed_reported else [])


def not_null(column: str, **kw) -> Expectation:
    def v(df):
        s = df[column]
        return s.isna() | (s.astype(str).str.strip() == "")
    return Expectation("not_null", column, v, **kw)


def unique(column: str, **kw) -> Expectation:
    # keep=False flags ALL duplicates, not just the 2nd occurrence; nulls are ignored.
    return Expectation("unique", column,
                       lambda df: df[column].duplicated(keep=False) & df[column].notna(), **kw)


def in_set(column: str, allowed: set, **kw) -> Expectation:
    return Expectation("in_set", column,
                       lambda df: df[column].notna() & ~df[column].isin(allowed), **kw)


def in_range(column: str, min_value=None, max_value=None, **kw) -> Expectation:
    def v(df):
        s = pd.to_numeric(df[column], errors="coerce")
        bad = pd.Series(False, index=df.index)
        if min_value is not None:
            bad |= s < min_value
        if max_value is not None:
            bad |= s > max_value
        # Non-numeric but non-null values are violations too.
        return bad | (s.isna() & df[column].notna())
    return Expectation("in_range", column, v, **kw)


def matches_regex(column: str, pattern: str, **kw) -> Expectation:
    return Expectation("matches_regex", column,
                       lambda df: df[column].notna() & ~df[column].astype(str).str.fullmatch(pattern), **kw)


def valid_date(column: str, fmt: str = "%Y-%m-%d", **kw) -> Expectation:
    def v(df):
        parsed = pd.to_datetime(df[column], format=fmt, errors="coerce")
        return parsed.isna() & df[column].notna()
    return Expectation("valid_date", column, v, **kw)
