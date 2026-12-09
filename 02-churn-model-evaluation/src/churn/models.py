"""Candidate models: a naive baseline, a linear model and gradient boosting."""
from __future__ import annotations

from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from .features import build_preprocessor


def candidates(seed: int = 0) -> dict[str, Pipeline]:
    return {
        "baseline_prior": Pipeline(
            [("prep", build_preprocessor()), ("clf", DummyClassifier(strategy="prior"))]
        ),
        "logistic_regression": Pipeline(
            [
                ("prep", build_preprocessor()),
                ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
            ]
        ),
        "hist_gradient_boosting": Pipeline(
            [
                ("prep", build_preprocessor(scale_numeric=False)),
                (
                    "clf",
                    HistGradientBoostingClassifier(
                        max_depth=4, learning_rate=0.08, max_iter=200, random_state=seed
                    ),
                ),
            ]
        ),
    }
