"""End-to-end simulation of the MLOps loop.

Each period: score a new window -> monitor (drift + performance) -> if triggered,
train a challenger on recent labelled data -> compare with the champion on a
holdout -> promote or reject -> log the decision.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

from .data import generate
from .monitor import monitor
from .promotion import Gate, decide
from .registry import ModelRegistry
from .training import evaluate, train

# (covariate_shift, concept_shift) per period: stable, gradual covariate drift, then concept drift.
DEFAULT_SCENARIO = [(0.0, 0.0), (0.0, 0.0), (0.3, 0.0), (0.7, 0.0), (0.7, 0.0), (0.7, 1.0), (0.7, 1.0)]


@dataclass
class PeriodLog:
    period: int
    drift_status: str
    drifted: list[str]
    auc_champion: float
    triggers: list[str]
    action: str  # "none" | "promoted" | "rejected"
    production_version: int
    reasons: list[str] = field(default_factory=list)


def bootstrap(registry: ModelRegistry, seed: int = 0, n: int = 4000) -> int:
    train_set = generate(n, seed)
    hold = generate(n // 2, seed + 1)
    model = train(train_set, seed)
    v = registry.register(model, evaluate(model, hold), {"kind": "logreg", "seed": seed}, reference=train_set.X)
    registry.to_staging(v)
    registry.promote(v, "bootstrap")
    return v


def run(registry_dir: str | Path, scenario=None, seed: int = 0, window: int = 2000,
        gate: Gate = Gate()) -> list[PeriodLog]:
    scenario = scenario or DEFAULT_SCENARIO
    reg = ModelRegistry(registry_dir)
    if reg.production_version is None:
        bootstrap(reg, seed)
    logs: list[PeriodLog] = []
    for period, (cov, con) in enumerate(scenario):
        base = seed * 1000 + period * 10
        win = generate(window, base + 100, cov, con)          # live traffic with delayed labels
        prod = reg.production_version
        model, ref = reg.load(prod), reg.load_reference(prod)
        baseline = reg.meta(prod)["metrics"]["auc"]
        res = monitor(model, ref, win, baseline)
        action, reasons = "none", []
        if res.retrain:
            train_set = generate(window * 2, base + 200, cov, con)   # recent labelled data
            holdout = generate(window, base + 300, cov, con)
            kind = "gbm" if con > 0 else "logreg"
            cand = train(train_set, seed + period, kind)
            cand_metrics = evaluate(cand, holdout)
            champ_metrics = evaluate(model, holdout)
            v = reg.register(cand, cand_metrics, {"kind": kind, "period": period},
                             reference=train_set.X, parent=prod)
            decision = decide(champ_metrics, cand_metrics, gate)
            reasons = decision.reasons
            if decision.promote:
                reg.to_staging(v)
                reg.promote(v, f"period {period}: {','.join(res.triggers)}")
                action = "promoted"
            else:
                reg.reject(v)
                action = "rejected"
        logs.append(PeriodLog(period, res.drift.status, res.drift.drifted, res.metrics["auc"],
                              res.triggers, action, reg.production_version, reasons))
    return logs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--registry", default="registry")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--report", default=None, help="optional JSON output path")
    args = ap.parse_args()
    logs = run(args.registry, seed=args.seed)
    print(f"{'per':>3} {'drift':>6} {'AUC':>6} {'action':>9} {'prod':>4}  triggers")
    for l in logs:
        print(f"{l.period:>3} {l.drift_status:>6} {l.auc_champion:>6.3f} {l.action:>9} v{l.production_version:<3} {';'.join(l.triggers)}")
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps([l.__dict__ for l in logs], indent=2))


if __name__ == "__main__":
    main()
