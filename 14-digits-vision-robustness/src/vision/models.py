"""Model zoo: each entry is a full Pipeline (features + scaler + classifier)."""
from __future__ import annotations

from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from .features import HOG, RawPixels


def build_models(seed: int = 0) -> dict[str, Pipeline]:
    return {
        "raw+logreg": Pipeline([
            ("feat", RawPixels()), ("scale", StandardScaler()),
            ("clf", LogisticRegression(max_iter=2000, random_state=seed)),
        ]),
        "raw+svm": Pipeline([
            ("feat", RawPixels()), ("scale", StandardScaler()),
            ("clf", SVC(kernel="rbf", gamma="scale", C=10, random_state=seed)),
        ]),
        "hog+svm": Pipeline([
            ("feat", HOG()), ("scale", StandardScaler()),
            ("clf", SVC(kernel="rbf", gamma="scale", C=10, random_state=seed)),
        ]),
        "hog+pca+svm": Pipeline([
            ("feat", HOG()), ("scale", StandardScaler()),
            ("pca", PCA(n_components=16, random_state=seed)),
            ("clf", SVC(kernel="rbf", gamma="scale", C=10, random_state=seed)),
        ]),
    }
