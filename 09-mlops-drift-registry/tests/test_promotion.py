from mlops.promotion import Gate, decide


def test_promotes_clear_winner():
    assert decide({"auc": 0.70, "brier": 0.22}, {"auc": 0.75, "brier": 0.21}).promote


def test_rejects_insufficient_gain():
    d = decide({"auc": 0.70, "brier": 0.22}, {"auc": 0.702, "brier": 0.22})
    assert not d.promote and "gain" in d.reasons[0]


def test_rejects_calibration_regression():
    d = decide({"auc": 0.70, "brier": 0.20}, {"auc": 0.80, "brier": 0.25})
    assert not d.promote and any("brier" in r for r in d.reasons)


def test_rejects_below_floor_even_if_better():
    assert not decide({"auc": 0.40, "brier": 0.3}, {"auc": 0.55, "brier": 0.25}, Gate(min_auc=0.6)).promote
