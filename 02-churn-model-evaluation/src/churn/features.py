"""Feature definitions and the preprocessing ColumnTransformer.

Preprocessing lives inside the sklearn Pipeline, so imputers/encoders are fit on
training folds only (no leakage) and are shipped together with the model.
"""
from __future__ import annotations

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

TARGET = "churn"
ID_COLUMN = "customer_id"
NUMERIC = ["tenure_months", "monthly_charges", "support_calls", "paperless_billing"]
CATEGORICAL = ["contract", "internet_service", "payment_method"]


def split_xy(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Return feature frame (id and target removed) and target series."""
    missing = [c for c in NUMERIC + CATEGORICAL + [TARGET] if c not in df.columns]
    if missing:
        raise ValueError(f"missing columns: {missing}")
    return df[NUMERIC + CATEGORICAL].copy(), df[TARGET].astype(int)


def build_preprocessor(scale_numeric: bool = True) -> ColumnTransformer:
    num_steps = [("impute", SimpleImputer(strategy="median"))]
    if scale_numeric:  # trees do not need scaling; linear models do
        num_steps.append(("scale", StandardScaler()))
    cat = Pipeline(
        [
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ]
    )
    return ColumnTransformer(
        [("num", Pipeline(num_steps), NUMERIC), ("cat", cat, CATEGORICAL)]
    )
