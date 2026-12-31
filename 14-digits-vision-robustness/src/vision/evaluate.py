"""Evaluation: clean accuracy, cross-validation, confusion analysis, robustness."""
from __future__ import annotations

from typing import Callable

import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_score

Perturbation = Callable[[np.ndarray], np.ndarray]


def cv_accuracy(model, X, y, folds: int = 5, seed: int = 0) -> tuple[float, float]:
    """Mean and std of stratified k-fold accuracy (the pipeline is refit per fold)."""
    cv = StratifiedKFold(folds, shuffle=True, random_state=seed)
    s = cross_val_score(model, X, y, cv=cv, scoring="accuracy")
    return float(s.mean()), float(s.std())


def most_confused(y_true, y_pred, top: int = 3) -> list[tuple[int, int, int]]:
    """Top off-diagonal confusion cells as (true, predicted, count)."""
    cm = confusion_matrix(y_true, y_pred)
    np.fill_diagonal(cm, 0)
    flat = np.dstack(np.unravel_index(np.argsort(-cm, axis=None), cm.shape))[0][:top]
    return [(int(t), int(p), int(cm[t, p])) for t, p in flat if cm[t, p] > 0]


def robustness_curve(model, X_test, y_test, make: Callable[[float], Perturbation],
                     levels: list[float]) -> dict[float, float]:
    """Accuracy of a fitted model as a perturbation gets stronger."""
    return {lvl: float(accuracy_score(y_test, model.predict(make(lvl)(X_test)))) for lvl in levels}
