"""Monitoring: decide whether the production model needs retraining.

Two independent triggers:
  * data drift   - input distributions moved (no labels needed, fast signal);
  * performance  - AUC on delayed labels fell below a fraction of its baseline.
"""
from __future__ import annotations

from dataclasses import dataclass

from .data import Batch
from .drift import DriftReport, detect_drift
from .training import evaluate


@dataclass(frozen=True)
class MonitorResult:
    drift: DriftReport
    metrics: dict
    performance_drop: bool
    retrain: bool
    triggers: list[str]


def monitor(model, reference_X, window: Batch, baseline_auc: float, max_auc_drop: float = 0.05,
            min_drifted_features: int = 1) -> MonitorResult:
    drift = detect_drift(reference_X, window.X)
    metrics = evaluate(model, window)
    drop = (baseline_auc - metrics["auc"]) > max_auc_drop
    triggers = []
    if len(drift.drifted) >= min_drifted_features:
        triggers.append("data_drift:" + ",".join(drift.drifted))
    if drop:
        triggers.append(f"performance_drop:{baseline_auc - metrics['auc']:.3f}")
    return MonitorResult(drift, metrics, drop, bool(triggers), triggers)
