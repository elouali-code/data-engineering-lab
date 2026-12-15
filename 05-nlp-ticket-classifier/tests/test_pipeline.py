import joblib
import pytest

from tickets.evaluate import misclassified, top_terms
from tickets.generate import generate
from tickets.models import build_candidates
from tickets.predict import predict
from tickets.train import compare, select_best, split


@pytest.fixture(scope="module")
def data():
    return generate(rows=1200, seed=11)


def test_split_is_stratified_and_disjoint(data):
    X_tr, X_te, y_tr, y_te = split(data)
    assert len(X_tr) + len(X_te) == len(data)
    assert set(X_tr.index).isdisjoint(X_te.index)
    ratio_tr = y_tr.value_counts(normalize=True)
    ratio_te = y_te.value_counts(normalize=True)
    assert (ratio_tr - ratio_te).abs().max() < 0.02


def test_models_beat_baseline(data):
    X_tr, _, y_tr, _ = split(data)
    res = compare(X_tr, y_tr, folds=3)
    base = res["baseline_majority"]["f1_macro_mean"]
    for name, r in res.items():
        if name != "baseline_majority":
            assert r["f1_macro_mean"] > base + 0.3, name
    assert select_best(res) != "baseline_majority"


def test_select_best_tie_breaks_on_variance():
    res = {
        "a": {"f1_macro_mean": 0.9, "f1_macro_std": 0.05},
        "b": {"f1_macro_mean": 0.9, "f1_macro_std": 0.01},
    }
    assert select_best(res) == "b"


def test_end_to_end_predict_and_roundtrip(data, tmp_path):
    X_tr, X_te, y_tr, y_te = split(data)
    model = build_candidates()["tfidf_words+logreg"].fit(X_tr, y_tr)
    path = tmp_path / "m.joblib"
    joblib.dump(model, path)
    loaded = joblib.load(path)
    assert (loaded.predict(X_te) == model.predict(X_te)).all()
    assert (loaded.predict(X_te) == y_te).mean() > 0.8
    out = predict(loaded, ["I was charged twice and want a refund", "the app crashes with error 500"])
    assert [o["category"] for o in out] == ["billing", "technical"]
    assert all(0 < o["confidence"] <= 1 for o in out)


def test_typo_robustness_of_char_ngrams(data):
    X_tr, _, y_tr, _ = split(data)
    model = build_candidates()["tfidf_words_chars+logreg"].fit(X_tr, y_tr)
    assert model.predict(["pleaes refnud the last paymnet on my credti card"])[0] == "billing"


def test_error_analysis_helpers(data):
    X_tr, X_te, y_tr, y_te = split(data)
    model = build_candidates()["tfidf_words+logreg"].fit(X_tr, y_tr)
    terms = top_terms(model, k=3)
    assert set(terms) == set(model.named_steps["clf"].classes_)
    assert all(len(v) == 3 for v in terms.values())
    errs = misclassified(X_te, y_te, model.predict(X_te))
    assert (errs["true"] != errs["pred"]).all()
    assert top_terms(build_candidates()["baseline_majority"]) == {}
