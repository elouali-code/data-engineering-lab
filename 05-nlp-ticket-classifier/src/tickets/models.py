"""Candidate model pipelines. Each one is a full sklearn Pipeline, so the
vectoriser is fitted inside every cross-validation fold (no leakage)."""
from __future__ import annotations

from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from tickets.preprocess import normalize


def _tfidf_words() -> TfidfVectorizer:
    return TfidfVectorizer(preprocessor=normalize, ngram_range=(1, 2), min_df=2, sublinear_tf=True)


def _tfidf_chars() -> TfidfVectorizer:
    # char n-grams inside word boundaries make the model robust to typos
    return TfidfVectorizer(preprocessor=normalize, analyzer="char_wb", ngram_range=(3, 5), min_df=3, sublinear_tf=True)


def build_candidates(seed: int = 42) -> dict[str, Pipeline]:
    return {
        "baseline_majority": Pipeline([("clf", DummyClassifier(strategy="most_frequent"))]),
        "tfidf_words+logreg": Pipeline(
            [("tfidf", _tfidf_words()), ("clf", LogisticRegression(max_iter=1000, random_state=seed))]
        ),
        "tfidf_words+svm": Pipeline([("tfidf", _tfidf_words()), ("clf", LinearSVC(random_state=seed))]),
        "tfidf_words_chars+logreg": Pipeline(
            [
                ("tfidf", FeatureUnion([("w", _tfidf_words()), ("c", _tfidf_chars())])),
                ("clf", LogisticRegression(max_iter=1000, random_state=seed)),
            ]
        ),
    }
