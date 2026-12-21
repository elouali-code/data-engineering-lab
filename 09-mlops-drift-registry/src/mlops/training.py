"""Training and evaluation helpers."""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .data import Batch


def build_model(seed: int = 0):
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=500, random_state=seed))


def build_challenger(seed: int = 0):
    return GradientBoostingClassifier(n_estimators=80, max_depth=3, random_state=seed)


def train(batch: Batch, seed: int = 0, kind: str = "logreg"):
    model = build_model(seed) if kind == "logreg" else build_challenger(seed)
    model.fit(batch.X, batch.y)
    return model


def evaluate(model, batch: Batch) -> dict:
    proba = model.predict_proba(batch.X)[:, 1]
    return {
        "auc": round(float(roc_auc_score(batch.y, proba)), 4),
        "brier": round(float(brier_score_loss(batch.y, proba)), 4),
        "accuracy": round(float(np.mean((proba >= 0.5) == batch.y)), 4),
        "n": int(len(batch)),
    }
