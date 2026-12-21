import numpy as np
import pytest

from mlops.data import generate
from mlops.drift import detect_drift, ks_two_sample, psi_categorical, psi_numeric


def test_psi_identical_is_zero():
    x = np.random.default_rng(0).normal(size=5000)
    assert psi_numeric(x, x) == pytest.approx(0.0, abs=1e-9)


def test_psi_grows_with_shift():
    rng = np.random.default_rng(1)
    ref = rng.normal(size=5000)
    small = psi_numeric(ref, rng.normal(0.1, 1, 5000))
    large = psi_numeric(ref, rng.normal(1.0, 1, 5000))
    assert small < 0.1 < 0.25 < large


def test_psi_categorical_handles_unseen_category():
    ref = np.array([0] * 90 + [1] * 10)
    cur = np.array([0] * 50 + [1] * 10 + [2] * 40)
    assert psi_categorical(ref, cur) > 0.25


def test_ks_same_vs_different():
    rng = np.random.default_rng(2)
    a = rng.normal(size=2000)
    _, p_same = ks_two_sample(a, rng.normal(size=2000))
    d, p_diff = ks_two_sample(a, rng.normal(0.5, 1, 2000))
    assert p_same > 0.01 and p_diff < 1e-6 and d > 0.1


def test_ks_matches_known_value():
    d, _ = ks_two_sample(np.array([1.0, 2, 3]), np.array([4.0, 5, 6]))
    assert d == 1.0


def test_detect_drift_flags_shifted_data_only():
    ref = generate(4000, 1).X
    assert detect_drift(ref, generate(4000, 2).X).status == "ok"
    rep = detect_drift(ref, generate(4000, 3, covariate_shift=0.8).X)
    assert rep.status == "alert" and "age" in rep.drifted
