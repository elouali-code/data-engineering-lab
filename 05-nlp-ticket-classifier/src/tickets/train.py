"""Compare candidate models with stratified CV, then fit the best on a train
split, score it once on a held-out test set and persist it."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split

from tickets.models import build_candidates

SEED = 42


def load(path: str) -> pd.DataFrame:
    df = pd.read_csv(path).dropna(subset=["text", "category"])
    return df  # duplicate texts are legitimate (customers repeat themselves)


def split(df: pd.DataFrame, test_size: float = 0.2, seed: int = SEED):
    return train_test_split(
        df["text"], df["category"], test_size=test_size, stratify=df["category"], random_state=seed
    )


def compare(X, y, folds: int = 5, seed: int = SEED) -> dict[str, dict[str, float]]:
    cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=seed)
    results = {}
    for name, pipe in build_candidates(seed).items():
        scores = cross_validate(pipe, X, y, cv=cv, scoring=["accuracy", "f1_macro"])
        results[name] = {
            "accuracy_mean": float(scores["test_accuracy"].mean()),
            "f1_macro_mean": float(scores["test_f1_macro"].mean()),
            "f1_macro_std": float(scores["test_f1_macro"].std()),
        }
    return results


def select_best(results: dict[str, dict[str, float]]) -> str:
    """Highest macro-F1; ties broken by lower variance across folds."""
    return max(results, key=lambda n: (round(results[n]["f1_macro_mean"], 6), -results[n]["f1_macro_std"]))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", default="data/tickets.csv")
    ap.add_argument("--model", default="models/model.joblib")
    ap.add_argument("--report", default="reports/metrics.json")
    args = ap.parse_args()

    df = load(args.input)
    X_train, X_test, y_train, y_test = split(df)
    cv_results = compare(X_train, y_train)
    best = select_best(cv_results)

    model = build_candidates(SEED)[best].fit(X_train, y_train)
    pred = model.predict(X_test)
    report = {
        "n_train": len(X_train),
        "n_test": len(X_test),
        "cv": cv_results,
        "best_model": best,
        "test": {
            "accuracy": float(accuracy_score(y_test, pred)),
            "f1_macro": float(f1_score(y_test, pred, average="macro")),
        },
    }
    Path(args.model).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, args.model)
    Path(args.report).write_text(json.dumps(report, indent=2))

    print(f"{'model':28s} {'acc':>7s} {'f1_macro':>9s} {'std':>6s}")
    for n, r in cv_results.items():
        print(f"{n:28s} {r['accuracy_mean']:7.3f} {r['f1_macro_mean']:9.3f} {r['f1_macro_std']:6.3f}")
    print(f"\nbest: {best}\nheld-out test: {report['test']}")


if __name__ == "__main__":
    main()
