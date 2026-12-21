"""Synthetic data generator with controllable covariate drift and concept drift.

Features
    age, income, usage (numeric) and plan (categorical: 0=basic, 1=plus, 2=pro).
Target
    A binary label drawn from a logistic model. ``covariate_shift`` moves the
    feature distributions (P(X) changes); ``concept_shift`` changes the
    relationship between features and label (P(y|X) changes).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

NUMERIC = ["age", "income", "usage"]
CATEGORICAL = ["plan"]
FEATURES = NUMERIC + CATEGORICAL
PLANS = 3


@dataclass(frozen=True)
class Batch:
    X: np.ndarray  # shape (n, 4), columns follow FEATURES
    y: np.ndarray  # shape (n,)

    def __len__(self) -> int:
        return len(self.y)

    def column(self, name: str) -> np.ndarray:
        return self.X[:, FEATURES.index(name)]


def generate(
    n: int,
    seed: int,
    covariate_shift: float = 0.0,
    concept_shift: float = 0.0,
) -> Batch:
    """Generate ``n`` rows.

    covariate_shift in [0, 1]: 0 = reference distribution, 1 = strongly shifted
        (older, richer, heavier users, more 'pro' plans).
    concept_shift in [0, 1]: 0 = reference relationship, 1 = usage effect
        flips sign and income effect vanishes.
    """
    rng = np.random.default_rng(seed)
    age = rng.normal(40 + 12 * covariate_shift, 10, n).clip(18, 90)
    income = rng.lognormal(10.5 + 0.5 * covariate_shift, 0.4, n)
    usage = rng.gamma(2.0 + 2.0 * covariate_shift, 10.0, n)
    plan_p = np.array([0.6, 0.3, 0.1]) * (1 - covariate_shift) + np.array([0.2, 0.3, 0.5]) * covariate_shift
    plan = rng.choice(PLANS, size=n, p=plan_p)

    usage_w = -0.05 * (1 - concept_shift) + 0.04 * concept_shift
    income_w = -0.00002 * (1 - concept_shift)
    z = (
        0.5
        + 0.02 * (age - 40)
        + income_w * (income - 40000)
        + usage_w * (usage - 20)
        - 0.4 * plan
    )
    p = 1.0 / (1.0 + np.exp(-z))
    y = (rng.random(n) < p).astype(int)
    X = np.column_stack([age, income, usage, plan])
    return Batch(X=X, y=y)
