"""Dataset loading. scikit-learn bundles the 8x8 digits set (no download)."""
from __future__ import annotations

import numpy as np
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split

IMG_SHAPE = (8, 8)


def load_images(seed: int = 0, test_size: float = 0.3):
    """Return stratified train/test splits with images shaped (n, 8, 8) in [0, 1]."""
    digits = load_digits()
    images = digits.images.astype(np.float64) / 16.0  # raw pixel range is 0..16
    return train_test_split(
        images, digits.target, test_size=test_size, random_state=seed, stratify=digits.target
    )
