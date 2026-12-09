import numpy as np
import pandas as pd
import pytest

from churn.evaluate import score
from churn.features import CATEGORICAL, NUMERIC, build_preprocessor, split_xy
from churn.generate import generate
from churn.metrics import (best_threshold, calibration_error, calibration_table,
                           expected_cost, ranking_metrics, threshold_metrics)
from churn.models import candidates
from churn.train import run


@pytest.fixture(scope="module")
def df():
    return generate(rows=2000, seed=1)


def test_generator_is_deterministic_and_has_missing_values():
    a, b = generate(300, seed=7), generate(300, seed=7)
    pd.testing.assert_frame_equal(a, b)
    assert a[["monthly_charges", "tenure_months", "contract"]].isna().any().any()
    assert set(a.churn.unique()) <= {0, 1}


def test_split_xy_drops_id_and_target(df):
    X, y = split_xy(df)
    assert list(X.columns) == NUMERIC + CATEGORICAL
    assert y.isin([0, 1]).all()


def test_split_xy_rejects_missing_columns(df):
    with pytest.raises(ValueError):
        split_xy(df.drop(columns=["contract"]))


def test_preprocessor_handles_nans_and_unseen_categories(df):
    X, _ = split_xy(df)
    prep = build_preprocessor().fit(X)
    X_new = X.head(3).copy()
    X_new.loc[X_new.index[0], "contract"] = "never-seen"
    out = prep.transform(X_new)
    assert not np.isnan(out).any()


def test_threshold_metrics_confusion_counts():
    m = threshold_metrics([1, 1, 0, 0], [0.9, 0.4, 0.6, 0.1], 0.5)
    assert (m["tp"], m["fn"], m["fp"], m["tn"]) == (1, 1, 1, 1)
    assert m["precision"] == 0.5 and m["recall"] == 0.5


def test_ranking_metrics_perfect_and_random():
    assert ranking_metrics([0, 1, 0, 1], [0.1, 0.9, 0.2, 0.8])["roc_auc"] == 1.0
    assert ranking_metrics([0, 1, 0, 1], [0.5] * 4)["roc_auc"] == 0.5


def test_best_threshold_shifts_with_costs():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 2000)
    p = np.clip(y * 0.3 + rng.random(2000) * 0.7, 0, 1)
    cheap_fn = best_threshold(y, p, cost_fn=1, cost_fp=10)
    costly_fn = best_threshold(y, p, cost_fn=10, cost_fp=1)
    assert costly_fn < cheap_fn  # expensive misses => flag more customers
    t = best_threshold(y, p, 10, 1)
    assert expected_cost(y, p, t, 10, 1) <= expected_cost(y, p, 0.5, 10, 1)


def test_calibration_perfectly_calibrated_has_low_error():
    rng = np.random.default_rng(1)
    p = rng.random(20000)
    y = (rng.random(20000) < p).astype(int)
    assert calibration_error(calibration_table(y, p)) < 0.02


def test_all_candidates_fit_and_predict_probabilities(df):
    X, y = split_xy(df)
    for name, pipe in candidates().items():
        proba = pipe.fit(X, y).predict_proba(X)[:, 1]
        assert proba.shape == (len(X),) and ((proba >= 0) & (proba <= 1)).all(), name


def test_training_beats_baseline_and_no_row_overlap(df):
    model, threshold, report = run(df, seed=0)
    assert report["best_model"] != "baseline_prior"
    assert report["cv"]["baseline_prior"]["roc_auc_mean"] == pytest.approx(0.5)
    assert report["test"]["roc_auc"] > 0.70
    assert 0 < threshold < 1
    assert sum(report["n_rows"].values()) == len(df)


def test_score_returns_one_row_per_customer(df):
    model, threshold, _ = run(df, seed=0)
    out = score({"model": model, "threshold": threshold}, df)
    assert len(out) == len(df) and out.churn_proba.between(0, 1).all()
    assert set(out.flagged.unique()) <= {0, 1}
