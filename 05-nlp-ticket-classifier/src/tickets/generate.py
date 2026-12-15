"""Generate a synthetic customer-support ticket dataset.

Real ticket data is private, so we build tickets from phrase templates. Each
category has its own vocabulary, but we deliberately inject noise so the task
is not trivial:
  * shared "generic" filler sentences that appear in every category,
  * a fraction of tickets get a keyword borrowed from another category,
  * random typos and casing noise,
  * a small share of labels are flipped (annotation errors).
"""
from __future__ import annotations

import argparse
import random
from pathlib import Path

import pandas as pd

CATEGORIES = {
    "billing": {
        "subjects": ["charged twice", "refund request", "invoice is wrong", "payment failed", "unexpected charge"],
        "details": [
            "I was charged twice for my subscription this month",
            "please refund the last payment on my credit card",
            "the invoice shows the wrong amount and VAT",
            "my payment was declined but the money left my account",
            "there is an unexpected charge on my bank statement",
            "I want to update my billing address and card",
        ],
    },
    "technical": {
        "subjects": ["app crashes", "cannot login", "error 500", "sync not working", "slow performance"],
        "details": [
            "the app crashes every time I open the dashboard",
            "I cannot login, the page shows an error after the password",
            "the API returns error 500 on every request since morning",
            "data sync is stuck and the upload never finishes",
            "the website is extremely slow and times out",
            "the mobile app freezes after the latest update",
        ],
    },
    "account": {
        "subjects": ["reset password", "change email", "delete account", "two factor", "profile update"],
        "details": [
            "I need to reset my password but the email never arrives",
            "how can I change the email address linked to my account",
            "please delete my account and all my personal data",
            "I lost my phone and cannot use two factor authentication",
            "I would like to update my profile name and picture",
            "my account was locked after several attempts",
        ],
    },
    "shipping": {
        "subjects": ["order not delivered", "wrong item", "tracking", "damaged package", "delivery delay"],
        "details": [
            "my order has not been delivered and tracking shows no update",
            "I received the wrong item in my package",
            "the parcel arrived damaged and the box was open",
            "the delivery is late, it was promised last week",
            "can you give me the tracking number for my shipment",
            "the courier left the package at the wrong address",
        ],
    },
    "feature_request": {
        "subjects": ["dark mode", "export to csv", "new integration", "bulk edit", "api access"],
        "details": [
            "it would be great to have a dark mode in the app",
            "please add an option to export reports to csv",
            "we need an integration with our calendar tool",
            "could you add bulk edit for several items at once",
            "I suggest adding webhooks to the public api",
            "a keyboard shortcut for search would be really useful",
        ],
    },
}

GENERIC = [
    "please help as soon as possible",
    "thanks in advance for your support",
    "this is the second time I write about it",
    "I am a long time customer",
    "let me know if you need more information",
    "hello team",
]


def _typo(word: str, rng: random.Random) -> str:
    if len(word) < 5:
        return word
    i = rng.randrange(1, len(word) - 1)
    return word[:i] + word[i + 1] + word[i] + word[i + 2 :]  # swap two letters


def _noisy(text: str, rng: random.Random, typo_rate: float) -> str:
    words = [_typo(w, rng) if rng.random() < typo_rate else w for w in text.split()]
    out = " ".join(words)
    return out.upper() if rng.random() < 0.05 else out


def make_ticket(category: str, rng: random.Random, cross_rate: float = 0.12, typo_rate: float = 0.04) -> str:
    spec = CATEGORIES[category]
    parts = [rng.choice(spec["details"])]
    if rng.random() < 0.5:
        parts.insert(0, rng.choice(spec["subjects"]))
    if rng.random() < cross_rate:  # confusing keyword from another category
        other = rng.choice([c for c in CATEGORIES if c != category])
        parts.append(rng.choice(CATEGORIES[other]["subjects"]))
    for _ in range(rng.randint(0, 2)):
        parts.append(rng.choice(GENERIC))
    rng.shuffle(parts) if rng.random() < 0.3 else None
    return _noisy(". ".join(parts), rng, typo_rate)


def generate(rows: int = 3000, seed: int = 42, label_noise: float = 0.02) -> pd.DataFrame:
    rng = random.Random(seed)
    cats = list(CATEGORIES)
    records = []
    for i in range(rows):
        cat = cats[i % len(cats)] if rng.random() < 0.5 else rng.choices(cats, weights=[4, 3, 2, 2, 1])[0]
        text = make_ticket(cat, rng)
        label = rng.choice([c for c in cats if c != cat]) if rng.random() < label_noise else cat
        records.append({"ticket_id": i + 1, "text": text, "category": label})
    return pd.DataFrame(records)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rows", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="data/tickets.csv")
    args = ap.parse_args()
    df = generate(args.rows, args.seed)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"wrote {len(df)} tickets to {args.out}")
    print(df["category"].value_counts().to_string())


if __name__ == "__main__":
    main()
