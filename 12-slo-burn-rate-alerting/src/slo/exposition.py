"""Prometheus text exposition format: render and parse (the subset we need).

Format example::

    # TYPE http_requests_total counter
    http_requests_total{code="200"} 1027
    http_request_duration_seconds_bucket{le="0.3"} 950
"""
from __future__ import annotations

import re

from .models import SeriesKey

_LINE = re.compile(
    r'^(?P<name>[a-zA-Z_:][a-zA-Z0-9_:]*)'
    r'(?:\{(?P<labels>[^}]*)\})?\s+(?P<value>\S+)$'
)
_LABEL = re.compile(r'([a-zA-Z_][a-zA-Z0-9_]*)="((?:[^"\\]|\\.)*)"')


class ParseError(ValueError):
    pass


def _fmt_value(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else repr(float(v))


def render(samples: dict[SeriesKey, float]) -> str:
    """Serialise samples to exposition text (deterministic order)."""
    lines: list[str] = []
    seen_types: set[str] = set()
    for key in sorted(samples, key=lambda k: (k.name, k.labels)):
        if key.name not in seen_types:
            kind = "counter" if key.name.endswith(("_total", "_bucket", "_count", "_sum")) else "gauge"
            lines.append(f"# TYPE {key.name} {kind}")
            seen_types.add(key.name)
        if key.labels:
            body = ",".join(f'{k}="{v}"' for k, v in key.labels)
            lines.append(f"{key.name}{{{body}}} {_fmt_value(samples[key])}")
        else:
            lines.append(f"{key.name} {_fmt_value(samples[key])}")
    return "\n".join(lines) + "\n"


def parse(text: str) -> dict[SeriesKey, float]:
    """Parse exposition text. Comments and blank lines are skipped."""
    out: dict[SeriesKey, float] = {}
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = _LINE.match(line)
        if not m:
            raise ParseError(f"line {n}: cannot parse {raw!r}")
        labels = dict(_LABEL.findall(m.group("labels") or ""))
        try:
            value = float(m.group("value"))
        except ValueError as e:
            raise ParseError(f"line {n}: bad value {m.group('value')!r}") from e
        out[SeriesKey.of(m.group("name"), **labels)] = value
    return out
