"""Predict the category of one or more ticket texts with probabilities/scores."""
from __future__ import annotations

import argparse

import joblib


def predict(model, texts: list[str]) -> list[dict]:
    labels = model.predict(texts)
    out = []
    for text, label in zip(texts, labels):
        row = {"text": text, "category": str(label)}
        if hasattr(model, "predict_proba"):
            row["confidence"] = float(max(model.predict_proba([text])[0]))
        out.append(row)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("texts", nargs="+")
    ap.add_argument("--model", default="models/model.joblib")
    args = ap.parse_args()
    for r in predict(joblib.load(args.model), args.texts):
        conf = f" ({r['confidence']:.2f})" if "confidence" in r else ""
        print(f"{r['category']}{conf}  <-  {r['text']}")


if __name__ == "__main__":
    main()
