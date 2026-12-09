"""Evaluation helpers: ranking metrics, threshold metrics, cost-based threshold, calibration."""
from __future__ import annotations

import numpy as np
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    precision_score,
    recall_score,
    roc_auc_score,
)


def ranking_metrics(y_true, proba) -> dict[str, float]:
    """Threshold-independent metrics."""
    return {
        "roc_auc": float(roc_auc_score(y_true, proba)),
        "pr_auc": float(average_precision_score(y_true, proba)),
        "brier": float(brier_score_loss(y_true, proba)),
    }


def threshold_metrics(y_true, proba, threshold: float) -> dict[str, float]:
    """Metrics at a given decision threshold."""
    y_true = np.asarray(y_true)
    pred = (np.asarray(proba) >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, pred, labels=[0, 1]).ravel()
    return {
        "threshold": float(threshold),
        "precision": float(precision_score(y_true, pred, zero_division=0)),
        "recall": float(recall_score(y_true, pred, zero_division=0)),
        "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn),
    }


def expected_cost(y_true, proba, threshold: float, cost_fn: float, cost_fp: float) -> float:
    """Total business cost: a missed churner (FN) costs more than a wasted offer (FP)."""
    m = threshold_metrics(y_true, proba, threshold)
    return m["fn"] * cost_fn + m["fp"] * cost_fp


def best_threshold(y_true, proba, cost_fn: float = 100.0, cost_fp: float = 20.0) -> float:
    """Scan thresholds and return the one minimising expected cost."""
    grid = np.linspace(0.02, 0.98, 97)
    costs = [expected_cost(y_true, proba, t, cost_fn, cost_fp) for t in grid]
    return float(grid[int(np.argmin(costs))])


def calibration_table(y_true, proba, bins: int = 10) -> list[dict[str, float]]:
    """Mean predicted probability vs observed churn rate per probability bin."""
    y_true, proba = np.asarray(y_true), np.asarray(proba)
    idx = np.minimum((proba * bins).astype(int), bins - 1)
    rows = []
    for b in range(bins):
        m = idx == b
        if m.any():
            rows.append(
                {"bin": b, "n": int(m.sum()),
                 "mean_predicted": float(proba[m].mean()),
                 "observed_rate": float(y_true[m].mean())}
            )
    return rows


def calibration_error(table: list[dict[str, float]]) -> float:
    """Expected calibration error: bin-size-weighted |predicted - observed|."""
    total = sum(r["n"] for r in table)
    return float(sum(r["n"] * abs(r["mean_predicted"] - r["observed_rate"]) for r in table) / total)
