"""Train the same model on a leaky and a point-in-time correct training set."""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .definitions import ALL_VIEWS
from .offline import leaky_join, point_in_time_join
from .online import OnlineStore


def feature_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if "__" in c and not c.endswith("__age_ts")]


def evaluate(train: pd.DataFrame, test: pd.DataFrame) -> float:
    cols = feature_columns(train)
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    x_tr, x_te = train[cols].fillna(0.0), test[cols].fillna(0.0)
    model.fit(x_tr, train["churned"])
    return roc_auc_score(test["churned"], model.predict_proba(x_te)[:, 1])


def load(data: Path):
    frames = {
        "activity": pd.read_csv(data / "activity.csv", parse_dates=["feature_ts"]),
        "profile": pd.read_csv(data / "profile.csv", parse_dates=["feature_ts"]),
    }
    labels = pd.read_csv(data / "labels.csv", parse_dates=["event_ts"])
    return frames, labels


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    a = ap.parse_args()
    frames, labels = load(Path(a.data))
    cut = labels["event_ts"].quantile(0.7)
    tr, te = labels[labels.event_ts <= cut], labels[labels.event_ts > cut]

    print("== Offline: leaky join vs point-in-time join ==")
    # Evaluation is always done on point-in-time features: that is what production sees.
    te_pit = point_in_time_join(te, ALL_VIEWS, frames)
    auc_leaky = evaluate(leaky_join(tr, ALL_VIEWS, frames), te_pit)
    auc_pit = evaluate(point_in_time_join(tr, ALL_VIEWS, frames), te_pit)
    # What a careless team would REPORT: evaluate leaky on leaky.
    auc_leaky_reported = evaluate(leaky_join(tr, ALL_VIEWS, frames), leaky_join(te, ALL_VIEWS, frames))
    print(f"leaky train, leaky eval (reported, misleading): AUC={auc_leaky_reported:.3f}")
    print(f"leaky train, real-world eval                  : AUC={auc_leaky:.3f}")
    print(f"point-in-time train, real-world eval          : AUC={auc_pit:.3f}")

    print("\n== Online: materialize and serve ==")
    store = OnlineStore(ALL_VIEWS)
    now = te["event_ts"].min().floor("D")
    for v in ALL_VIEWS:
        n = store.materialize(v.name, frames[v.name], now)
        print(f"materialized {n} entities for view {v.name!r} as of {now}")
    print(store.get_features("activity", [0, 1, 2], now).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
