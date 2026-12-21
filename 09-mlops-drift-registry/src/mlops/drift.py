"""Drift statistics implemented from scratch (numpy only) so they can be studied.

* PSI  - Population Stability Index, for numeric (binned by reference quantiles)
         and categorical features.
* KS   - two-sample Kolmogorov-Smirnov statistic and asymptotic p-value.
* Report - per-feature verdicts using conventional thresholds.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .data import CATEGORICAL, FEATURES, NUMERIC

EPS = 1e-4
PSI_WARN = 0.10   # < 0.10 stable, 0.10-0.25 moderate shift
PSI_ALERT = 0.25  # >= 0.25 significant shift


def _psi_from_counts(ref: np.ndarray, cur: np.ndarray) -> float:
    p = np.maximum(ref / ref.sum(), EPS)
    q = np.maximum(cur / cur.sum(), EPS)
    return float(np.sum((q - p) * np.log(q / p)))


def psi_numeric(reference: np.ndarray, current: np.ndarray, bins: int = 10) -> float:
    """PSI with bin edges taken from reference quantiles (so each ref bin ~ 1/bins)."""
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    ref_counts, _ = np.histogram(reference, bins=edges)
    cur_counts, _ = np.histogram(current, bins=edges)
    return _psi_from_counts(ref_counts.astype(float), cur_counts.astype(float))


def psi_categorical(reference: np.ndarray, current: np.ndarray) -> float:
    cats = np.union1d(np.unique(reference), np.unique(current))
    ref_counts = np.array([(reference == c).sum() for c in cats], dtype=float)
    cur_counts = np.array([(current == c).sum() for c in cats], dtype=float)
    return _psi_from_counts(ref_counts, cur_counts)


def ks_two_sample(a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """Return (D statistic, asymptotic two-sided p-value)."""
    a, b = np.sort(a), np.sort(b)
    grid = np.concatenate([a, b])
    cdf_a = np.searchsorted(a, grid, side="right") / len(a)
    cdf_b = np.searchsorted(b, grid, side="right") / len(b)
    d = float(np.max(np.abs(cdf_a - cdf_b)))
    en = math.sqrt(len(a) * len(b) / (len(a) + len(b)))
    lam = (en + 0.12 + 0.11 / en) * d
    p = 2.0 * sum((-1) ** (k - 1) * math.exp(-2.0 * (k * lam) ** 2) for k in range(1, 101))
    return d, float(min(max(p, 0.0), 1.0))


@dataclass(frozen=True)
class FeatureDrift:
    feature: str
    psi: float
    ks: float | None
    ks_pvalue: float | None
    status: str  # "ok" | "warn" | "alert"


@dataclass(frozen=True)
class DriftReport:
    features: list[FeatureDrift]

    @property
    def drifted(self) -> list[str]:
        return [f.feature for f in self.features if f.status == "alert"]

    @property
    def status(self) -> str:
        statuses = {f.status for f in self.features}
        return "alert" if "alert" in statuses else "warn" if "warn" in statuses else "ok"

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "drifted": self.drifted,
            "features": [f.__dict__ for f in self.features],
        }


def _status(psi: float) -> str:
    return "alert" if psi >= PSI_ALERT else "warn" if psi >= PSI_WARN else "ok"


def detect_drift(reference: np.ndarray, current: np.ndarray) -> DriftReport:
    """Compare two (n, len(FEATURES)) matrices column by column."""
    out: list[FeatureDrift] = []
    for i, name in enumerate(FEATURES):
        r, c = reference[:, i], current[:, i]
        if name in NUMERIC:
            psi = psi_numeric(r, c)
            d, p = ks_two_sample(r, c)
            out.append(FeatureDrift(name, round(psi, 4), round(d, 4), round(p, 6), _status(psi)))
        elif name in CATEGORICAL:
            psi = psi_categorical(r, c)
            out.append(FeatureDrift(name, round(psi, 4), None, None, _status(psi)))
    return DriftReport(out)
