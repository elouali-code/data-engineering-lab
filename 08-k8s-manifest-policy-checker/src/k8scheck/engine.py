"""Run the registered rules over a manifest set."""
from __future__ import annotations

from .loader import Manifest
from .rules import REGISTRY, Context, Finding


def check(manifests: list[Manifest], ctx: Context | None = None,
          disabled: set[str] | None = None) -> list[Finding]:
    ctx = ctx or Context()
    disabled = disabled or set()
    findings: list[Finding] = []
    for rule_id, (severity, fn) in sorted(REGISTRY.items()):
        if rule_id in disabled:
            continue
        for resource, message in fn(manifests, ctx):
            findings.append(Finding(rule_id, severity, resource, message))
    return findings


def exit_code(findings: list[Finding], strict: bool = False) -> int:
    """1 if any error (or any finding at all when strict), else 0."""
    if strict:
        return 1 if findings else 0
    return 1 if any(f.severity == "error" for f in findings) else 0
