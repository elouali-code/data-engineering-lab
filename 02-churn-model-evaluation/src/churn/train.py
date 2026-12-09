"""Train: cross-validate candidates, pick the best, tune the threshold, evaluate on held-out test."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split

from .features import split_xy
from .metrics import (best_threshold, calibration_error, calibration_table,
                      ranking_metrics, threshold_metrics)
from .models import candidates


def run(df: pd.DataFrame, seed: int = 0, cost_fn: float = 100.0, cost_fp: float = 20.0):
    X, y = split_xy(df)
    # Three-way split: train (CV model selection) / valid (threshold) / test (final report).
    X_tmp, X_test, y_tmp, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=seed)
    X_train, X_val, y_train, y_val = train_test_split(
        X_tmp, y_tmp, test_size=0.25, stratify=y_tmp, random_state=seed)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    cv_results = {}
    for name, pipe in candidates(seed).items():
        res = cross_validate(pipe, X_train, y_train, cv=cv,
                             scoring=["roc_auc", "average_precision"])
        cv_results[name] = {
            "roc_auc_mean": float(res["test_roc_auc"].mean()),
            "roc_auc_std": float(res["test_roc_auc"].std()),
            "pr_auc_mean": float(res["test_average_precision"].mean()),
        }
    best_name = max(cv_results, key=lambda n: cv_results[n]["roc_auc_mean"])

    model = candidates(seed)[best_name].fit(X_train, y_train)
    threshold = best_threshold(y_val, model.predict_proba(X_val)[:, 1], cost_fn, cost_fp)

    proba_test = model.predict_proba(X_test)[:, 1]
    table = calibration_table(y_test, proba_test)
    report = {
        "best_model": best_name,
        "cv": cv_results,
        "threshold": threshold,
        "test": {
            **ranking_metrics(y_test, proba_test),
            "at_threshold": threshold_metrics(y_test, proba_test, threshold),
            "expected_calibration_error": calibration_error(table),
            "calibration": table,
        },
        "costs": {"false_negative": cost_fn, "false_positive": cost_fp},
        "n_rows": {"train": len(X_train), "valid": len(X_val), "test": len(X_test)},
    }
    return model, threshold, report


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", default="data/customers.csv")
    p.add_argument("--model", default="models/model.joblib")
    p.add_argument("--report", default="reports/metrics.json")
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()

    model, threshold, report = run(pd.read_csv(a.input), seed=a.seed)
    Path(a.model).parent.mkdir(parents=True, exist_ok=True)
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "threshold": threshold}, a.model)
    Path(a.report).write_text(json.dumps(report, indent=2))

    print(f"{'model':26s} {'CV ROC-AUC':>12s} {'CV PR-AUC':>10s}")
    for n, r in report["cv"].items():
        print(f"{n:26s} {r['roc_auc_mean']:.3f}±{r['roc_auc_std']:.3f} {r['pr_auc_mean']:>10.3f}")
    t = report["test"]
    print(f"\nbest: {report['best_model']}  threshold={threshold:.2f}")
    print(f"test ROC-AUC={t['roc_auc']:.3f} PR-AUC={t['pr_auc']:.3f} "
          f"precision={t['at_threshold']['precision']:.2f} recall={t['at_threshold']['recall']:.2f} "
          f"ECE={t['expected_calibration_error']:.3f}")


if __name__ == "__main__":
    main()
