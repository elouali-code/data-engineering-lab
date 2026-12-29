"""A Suite runs many expectations and decides pass/fail for a pipeline gate."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import pandas as pd

from .expectations import Expectation, Result


@dataclass
class Report:
    results: list[Result]

    @property
    def errors(self) -> list[Result]:
        return [r for r in self.results if r.severity == "error" and not r.passed]

    @property
    def warnings(self) -> list[Result]:
        return [r for r in self.results if r.severity == "warn" and not r.passed]

    @property
    def success(self) -> bool:
        # Only 'error' severity blocks the pipeline; warnings are informational.
        return not self.errors

    def to_text(self) -> str:
        lines = []
        for r in self.results:
            status = "PASS" if r.passed else ("FAIL" if r.severity == "error" else "WARN")
            extra = "" if r.passed else f" {r.failed}/{r.total} rows ({r.failure_rate:.0%}) e.g. idx {r.sample_index}"
            lines.append(f"[{status}] {r.name}({r.column}){extra}")
        lines.append(f"RESULT: {'SUCCESS' if self.success else 'FAILED'} "
                     f"({len(self.errors)} errors, {len(self.warnings)} warnings)")
        return "\n".join(lines)


class Suite:
    def __init__(self, expectations: Iterable[Expectation] = ()):
        self.expectations = list(expectations)

    def add(self, e: Expectation) -> "Suite":
        self.expectations.append(e)
        return self

    def run(self, df: pd.DataFrame) -> Report:
        return Report([e.run(df) for e in self.expectations])

    def split(self, df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Quarantine pattern: (clean_rows, rejected_rows) using only 'error' checks."""
        bad = pd.Series(False, index=df.index)
        for e in self.expectations:
            if e.severity == "error" and e.column in df.columns:
                bad |= e.violations(df).fillna(False).astype(bool)
        return df[~bad], df[bad]
