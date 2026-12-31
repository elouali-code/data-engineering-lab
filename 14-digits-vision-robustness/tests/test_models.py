import numpy as np
import pytest

from vision import augment
from vision.data import load_images
from vision.evaluate import cv_accuracy, most_confused, robustness_curve
from vision.models import build_models


@pytest.fixture(scope="module")
def split():
    return load_images()


@pytest.fixture(scope="module")
def fitted(split):
    Xtr, _, ytr, _ = split
    return {n: m.fit(Xtr, ytr) for n, m in build_models().items()}


def test_split_is_stratified_and_scaled(split):
    Xtr, Xte, ytr, yte = split
    assert Xtr.shape[1:] == (8, 8) and 0 <= Xtr.min() and Xtr.max() <= 1
    assert abs(len(Xte) / (len(Xte) + len(Xtr)) - 0.3) < 0.01
    assert set(np.unique(ytr)) == set(range(10))


def test_all_models_clear_accuracy_floor(split, fitted):
    _, Xte, _, yte = split
    for name, m in fitted.items():
        assert (m.predict(Xte) == yte).mean() > 0.85, name


def test_hog_more_robust_to_shift_than_raw(split, fitted):
    _, Xte, _, yte = split
    make = lambda l: (lambda X: augment.shift(X, int(l), 0))
    raw = robustness_curve(fitted["raw+svm"], Xte, yte, make, [1])[1]
    hog = robustness_curve(fitted["hog+svm"], Xte, yte, make, [1])[1]
    assert hog > raw


def test_robustness_degrades_with_noise(split, fitted):
    _, Xte, _, yte = split
    c = robustness_curve(fitted["hog+svm"], Xte, yte,
                         lambda l: (lambda X: augment.gaussian_noise(X, l)), [0.0, 0.6])
    assert c[0.0] > c[0.6]


def test_augmentation_helps_raw_model_under_shift(split):
    Xtr, Xte, ytr, yte = split
    Xs = augment.shift(Xte, 1, 0)
    base = build_models()["raw+svm"].fit(Xtr, ytr)
    Xa, ya = augment.augment_training_set(Xtr, ytr)
    aug = build_models()["raw+svm"].fit(Xa, ya)
    assert (aug.predict(Xs) == yte).mean() > (base.predict(Xs) == yte).mean()


def test_cv_accuracy_returns_sane_values(split):
    Xtr, _, ytr, _ = split
    mean, std = cv_accuracy(build_models()["hog+svm"], Xtr, ytr, folds=3)
    assert 0.9 < mean <= 1.0 and 0 <= std < 0.05


def test_most_confused_ignores_diagonal():
    y = [0, 0, 1, 1, 1]
    p = [0, 1, 1, 0, 0]
    assert most_confused(y, p, top=2) == [(1, 0, 2), (0, 1, 1)]
