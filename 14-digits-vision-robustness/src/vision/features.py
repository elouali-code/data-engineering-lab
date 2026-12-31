"""Feature extractors. Each maps images (n, h, w) -> a 2D feature matrix.

They are sklearn transformers so they can live inside a Pipeline and be
cross-validated without leakage.
"""
from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin


class RawPixels(BaseEstimator, TransformerMixin):
    """Flatten the image: the naive baseline (sensitive to any shift)."""

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = np.asarray(X)
        return X.reshape(len(X), -1)


def gradients(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Central-difference gradients (gx, gy) with zero padding at the border."""
    p = np.pad(img, 1)
    gx = p[1:-1, 2:] - p[1:-1, :-2]
    gy = p[2:, 1:-1] - p[:-2, 1:-1]
    return gx, gy


class HOG(BaseEstimator, TransformerMixin):
    """Histogram of Oriented Gradients, implemented from scratch with numpy.

    Steps: gradients -> magnitude/orientation -> per-cell orientation
    histograms (magnitude-weighted, unsigned 0..180 degrees) -> L2 block norm.
    Blocks here are the whole image's cells, which suits tiny 8x8 inputs.
    """

    def __init__(self, cell: int = 4, bins: int = 8, eps: float = 1e-6):
        self.cell = cell
        self.bins = bins
        self.eps = eps

    def fit(self, X, y=None):
        return self

    def _one(self, img: np.ndarray) -> np.ndarray:
        gx, gy = gradients(img)
        mag = np.hypot(gx, gy)
        ang = (np.degrees(np.arctan2(gy, gx)) % 180.0)
        h, w = img.shape
        c = self.cell
        feats = []
        for r in range(0, h - h % c, c):
            for q in range(0, w - w % c, c):
                m = mag[r : r + c, q : q + c].ravel()
                a = ang[r : r + c, q : q + c].ravel()
                idx = np.minimum((a / (180.0 / self.bins)).astype(int), self.bins - 1)
                feats.append(np.bincount(idx, weights=m, minlength=self.bins))
        v = np.concatenate(feats)
        return v / np.sqrt(np.sum(v**2) + self.eps**2)

    def transform(self, X):
        return np.vstack([self._one(img) for img in np.asarray(X)])
