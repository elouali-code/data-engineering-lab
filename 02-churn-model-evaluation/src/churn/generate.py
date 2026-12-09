"""Generate a synthetic telecom customer-churn dataset.

Churn is drawn from a logistic model over known drivers, so a good classifier
should be able to recover the signal. Noise and missing values are injected on
purpose to make the preprocessing realistic.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

CONTRACTS = ["month-to-month", "one-year", "two-year"]
INTERNET = ["fiber", "dsl", "none"]
PAYMENT = ["card", "bank_transfer", "electronic_check", "mail"]


def generate(rows: int = 6000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    contract = rng.choice(CONTRACTS, rows, p=[0.55, 0.25, 0.20])
    internet = rng.choice(INTERNET, rows, p=[0.45, 0.35, 0.20])
    payment = rng.choice(PAYMENT, rows, p=[0.3, 0.25, 0.3, 0.15])
    tenure = rng.integers(0, 73, rows)
    base = np.where(internet == "fiber", 70, np.where(internet == "dsl", 50, 20))
    monthly = np.round(base + rng.normal(0, 8, rows), 2).clip(10)
    support_calls = rng.poisson(1.5, rows)
    paperless = rng.integers(0, 2, rows)

    logit = (
        -0.5
        + 1.2 * (contract == "month-to-month")
        - 1.0 * (contract == "two-year")
        - 0.04 * tenure
        + 0.015 * (monthly - 50)
        + 0.35 * support_calls
        + 0.5 * (payment == "electronic_check")
        + 0.3 * paperless
        + rng.normal(0, 0.5, rows)
    )
    churn = rng.random(rows) < 1 / (1 + np.exp(-logit))

    df = pd.DataFrame(
        {
            "customer_id": [f"C{i:05d}" for i in range(rows)],
            "tenure_months": tenure,
            "monthly_charges": monthly,
            "support_calls": support_calls,
            "paperless_billing": paperless,
            "contract": contract,
            "internet_service": internet,
            "payment_method": payment,
            "churn": churn.astype(int),
        }
    )
    # Inject missing values (~3%) so the imputers have work to do.
    for col in ["monthly_charges", "tenure_months", "contract"]:
        mask = rng.random(rows) < 0.03
        df[col] = df[col].astype(object).where(~mask, np.nan)
    df["monthly_charges"] = pd.to_numeric(df["monthly_charges"])
    df["tenure_months"] = pd.to_numeric(df["tenure_months"])
    return df


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rows", type=int, default=6000)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--out", default="data/customers.csv")
    a = p.parse_args()
    df = generate(a.rows, a.seed)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(a.out, index=False)
    print(f"wrote {len(df)} rows to {a.out} (churn rate {df.churn.mean():.1%})")


if __name__ == "__main__":
    main()
