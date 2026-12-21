"""Render findings as text or JSON."""
from __future__ import annotations

import json
from dataclasses import asdict

from .rules import Finding


def as_text(findings: list[Finding]) -> str:
    if not findings:
        return "OK: no policy violations."
    lines = [f"[{f.severity.upper():7}] {f.rule:26} {f.resource}: {f.message}" for f in findings]
    errors = sum(f.severity == "error" for f in findings)
    lines.append(f"{len(findings)} finding(s): {errors} error(s), {len(findings) - errors} warning(s).")
    return "\n".join(lines)


def as_json(findings: list[Finding]) -> str:
    return json.dumps([asdict(f) for f in findings], indent=2)
