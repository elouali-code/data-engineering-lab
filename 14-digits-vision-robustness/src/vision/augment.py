"""Image perturbations used both for robustness tests and training augmentation."""
from __future__ import annotations

import numpy as np


def shift(images: np.ndarray, dx: int, dy: int) -> np.ndarray:
    """Translate by (dx, dy) pixels, filling with zeros (no wrap-around)."""
    out = np.zeros_like(images)
    h, w = images.shape[1:]
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    if abs(dx) < w and abs(dy) < h:
        out[:, yd, xd] = images[:, ys, xs]
    return out


def gaussian_noise(images: np.ndarray, sigma: float, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.clip(images + rng.normal(0.0, sigma, images.shape), 0.0, 1.0)


def occlude(images: np.ndarray, size: int, seed: int = 0) -> np.ndarray:
    """Black out a random size x size square in every image."""
    rng = np.random.default_rng(seed)
    out = images.copy()
    h, w = images.shape[1:]
    for i in range(len(out)):
        r = rng.integers(0, h - size + 1)
        c = rng.integers(0, w - size + 1)
        out[i, r : r + size, c : c + size] = 0.0
    return out


def augment_training_set(images: np.ndarray, labels: np.ndarray, seed: int = 0):
    """Return originals plus 4 one-pixel shifts and a noisy copy (6x the data)."""
    parts = [images]
    for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
        parts.append(shift(images, dx, dy))
    parts.append(gaussian_noise(images, 0.1, seed))
    return np.concatenate(parts), np.tile(labels, len(parts))
