"""Error analysis for a trained model: per-class metrics, confusion matrix,
most informative words per class and a sample of misclassified tickets."""
from __future__ import annotations

import argparse

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix

from tickets.train import load, split


def top_terms(model, k: int = 5) -> dict[str, list[str]]:
    """Highest-weight features per class for a linear model on a (union of) TF-IDF vectoriser(s)."""
    clf = model.named_steps["clf"]
    if not hasattr(clf, "coef_"):
        return {}
    vec = model.named_steps["tfidf"]
    names = np.array(vec.get_feature_names_out())
    return {cls: names[np.argsort(clf.coef_[i])[::-1][:k]].tolist() for i, cls in enumerate(clf.classes_)}


def misclassified(X, y_true, y_pred) -> pd.DataFrame:
    df = pd.DataFrame({"text": X.values, "true": y_true.values, "pred": y_pred})
    return df[df["true"] != df["pred"]]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", default="data/tickets.csv")
    ap.add_argument("--model", default="models/model.joblib")
    ap.add_argument("--errors", type=int, default=5)
    args = ap.parse_args()

    model = joblib.load(args.model)
    _, X_test, _, y_test = split(load(args.input))  # same split as training (fixed seed)
    pred = model.predict(X_test)

    print(classification_report(y_test, pred, digits=3))
    labels = sorted(y_test.unique())
    cm = pd.DataFrame(confusion_matrix(y_test, pred, labels=labels), index=labels, columns=labels)
    print("Confusion matrix (rows = true, cols = predicted)\n", cm, "\n")
    for cls, terms in top_terms(model).items():
        print(f"{cls:16s} {', '.join(terms)}")
    errs = misclassified(X_test, y_test, pred)
    print(f"\n{len(errs)} misclassified; sample:")
    print(errs.head(args.errors).to_string(index=False))


if __name__ == "__main__":
    main()
