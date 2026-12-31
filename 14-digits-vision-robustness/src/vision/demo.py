"""Run the full comparison: CV, test accuracy, confusion and robustness tables."""
from __future__ import annotations

from . import augment
from .data import load_images
from .evaluate import cv_accuracy, most_confused, robustness_curve
from .models import build_models


def main() -> None:
    Xtr, Xte, ytr, yte = load_images()
    models = build_models()

    print("== Clean performance ==")
    print(f"{'model':<14}{'cv mean':>9}{'cv std':>8}{'test':>8}")
    for name, m in models.items():
        mean, std = cv_accuracy(m, Xtr, ytr)
        m.fit(Xtr, ytr)
        print(f"{name:<14}{mean:>9.3f}{std:>8.3f}{(m.predict(Xte) == yte).mean():>8.3f}")

    print("\n== Robustness: accuracy under 1-pixel shift, noise, occlusion ==")
    perts = {
        "shift(px)": (lambda l: (lambda X: augment.shift(X, int(l), 0)), [0, 1, 2]),
        "noise(sigma)": (lambda l: (lambda X: augment.gaussian_noise(X, l)), [0.0, 0.2, 0.4]),
        "occlude(px)": (lambda l: (lambda X: augment.occlude(X, int(l))), [0, 2, 3]),
    }
    for pname, (make, levels) in perts.items():
        print(f"-- {pname} levels {levels}")
        for name, m in models.items():
            curve = robustness_curve(m, Xte, yte, make, levels)
            print(f"   {name:<14}" + "  ".join(f"{v:.3f}" for v in curve.values()))

    print("\n== Augmentation effect (raw+svm vs hog+svm, shift=1) ==")
    Xa, ya = augment.augment_training_set(Xtr, ytr)
    for name in ["raw+svm", "hog+svm"]:
        base = build_models()[name].fit(Xtr, ytr)
        aug = build_models()[name].fit(Xa, ya)
        Xs = augment.shift(Xte, 1, 0)
        print(f"{name:<10} plain {(base.predict(Xs) == yte).mean():.3f}"
              f"  augmented {(aug.predict(Xs) == yte).mean():.3f}")

    best = models["hog+svm"]
    print("\n== Most confused pairs (hog+svm, true -> pred, count) ==")
    print(most_confused(yte, best.predict(Xte)))


if __name__ == "__main__":
    main()
