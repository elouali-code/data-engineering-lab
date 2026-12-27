"""Run a scenario and print the alert timeline and budget report."""
from __future__ import annotations

import argparse

from .alerting import DEFAULT_RULES, replay
from .burn import budget_remaining
from .models import DAY, HOUR, MINUTE, SLO
from .promrules import render_rules
from .simulator import run, scenarios


def fmt(seconds: int) -> str:
    d, rem = divmod(seconds, DAY)
    h, rem = divmod(rem, HOUR)
    m = rem // MINUTE
    return f"day {d} {h:02d}:{m:02d}"


def main(argv: list[str] | None = None) -> int:
    all_scenarios = scenarios()
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--scenario", choices=sorted(all_scenarios), default="outage")
    ap.add_argument("--target", type=float, default=0.999)
    ap.add_argument("--latency", type=float, default=None,
                    help="evaluate a latency SLO with this bucket bound (seconds)")
    ap.add_argument("--prom-rules", action="store_true",
                    help="print the equivalent Prometheus alerting rules and exit")
    args = ap.parse_args(argv)

    sc = all_scenarios[args.scenario]
    slo = SLO("latency" if args.latency else "availability", args.target,
              period=7 * DAY, latency_threshold=args.latency)
    if args.prom_rules:
        print(render_rules(slo, DEFAULT_RULES), end="")
        return 0
    db = run(sc)
    alerts = replay(db, slo, DEFAULT_RULES, start=HOUR, end=sc.duration, step=5 * MINUTE)

    print(f"Scenario: {sc.name} - {sc.description}")
    print(f"SLO: {slo.name} {slo.target:.3%} over 7 days (budget {slo.error_budget:.3%})")
    if not alerts:
        print("Alerts: none")
    for a in alerts:
        end = fmt(a.resolved_at) if a.resolved_at is not None else "still firing"
        print(f"  [{a.rule.severity:6}] {a.rule.name:12} fired {fmt(a.fired_at)} -> {end}"
              f" (peak long-window burn {a.peak_burn:.1f})")
    print(f"Error budget remaining at end: {budget_remaining(db, slo, sc.duration):.1%}")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
