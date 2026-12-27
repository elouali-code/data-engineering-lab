"""Export the burn-rate rules as a Prometheus alerting rules file (YAML).

Shows how the logic implemented here maps onto real PromQL, so the same policy
can run in production. Plain string rendering keeps the project dependency-free.
"""
from __future__ import annotations

from .alerting import Rule
from .models import SLO


def _dur(seconds: int) -> str:
    for unit, size in (("d", 86400), ("h", 3600), ("m", 60)):
        if seconds % size == 0:
            return f"{seconds // size}{unit}"
    return f"{seconds}s"


def error_ratio_expr(slo: SLO, window: int) -> str:
    w = _dur(window)
    if slo.latency_threshold is not None:
        return (f'1 - (sum(rate(http_request_duration_seconds_bucket{{le="{slo.latency_threshold}"}}[{w}]))'
                f' / sum(rate(http_request_duration_seconds_count[{w}])))')
    return (f'sum(rate(http_requests_total{{code=~"5.."}}[{w}]))'
            f' / sum(rate(http_requests_total[{w}]))')


def alert_expr(slo: SLO, rule: Rule) -> str:
    limit = f"{rule.threshold} * {slo.error_budget:.6g}"
    return (f"({error_ratio_expr(slo, rule.long_window)}) > ({limit})\n"
            f"and\n({error_ratio_expr(slo, rule.short_window)}) > ({limit})")


def render_rules(slo: SLO, rules: tuple[Rule, ...]) -> str:
    out = ["groups:", f"  - name: slo-{slo.name}", "    rules:"]
    for r in rules:
        out.append(f"      - alert: {slo.name.title()}{r.name.title().replace('-', '')}")
        out.append("        expr: |")
        out.extend("          " + line for line in alert_expr(slo, r).splitlines())
        out.append("        labels:")
        out.append(f"          severity: {r.severity}")
        out.append("        annotations:")
        out.append(f'          summary: "{slo.name} burn rate above {r.threshold}x '
                   f'over {_dur(r.long_window)} and {_dur(r.short_window)}"')
    return "\n".join(out) + "\n"
