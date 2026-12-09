"""Load a saved model and score a CSV; print the confusion matrix and top-risk customers."""
from __future__ import annotations

import argparse

import joblib
import pandas as pd

from .features import ID_COLUMN, TARGET, split_xy
from .metrics import threshold_metrics


def score(artifact: dict, df: pd.DataFrame) -> pd.DataFrame:
    """Return customer ids with churn probability and the thresholded decision."""
    X = df[[c for c in df.columns if c not in (ID_COLUMN, TARGET)]]
    proba = artifact["model"].predict_proba(X)[:, 1]
    return pd.DataFrame({ID_COLUMN: df[ID_COLUMN], "churn_proba": proba,
                         "flagged": (proba >= artifact["threshold"]).astype(int)})


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", default="data/customers.csv")
    p.add_argument("--model", default="models/model.joblib")
    p.add_argument("--top", type=int, default=5)
    a = p.parse_args()
    artifact = joblib.load(a.model)
    df = pd.read_csv(a.input)
    scored = score(artifact, df)
    _, y = split_xy(df)
    m = threshold_metrics(y, scored["churn_proba"], artifact["threshold"])
    print(f"(scored on the full file, including training rows: optimistic)\n{m}")
    print(scored.sort_values("churn_proba", ascending=False).head(a.top).to_string(index=False))


if __name__ == "__main__":
    main()
