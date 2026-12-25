"""Synthetic data: transactions, daily feature snapshots, profile updates and churn labels."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

START = pd.Timestamp("2026-01-01")
HORIZON_DAYS = 14
N_DAYS = 120


def make_transactions(n_users: int, seed: int = 0) -> pd.DataFrame:
    """Each user transacts as a Poisson process; ~40% of users churn (stop) at a random day."""
    rng = np.random.default_rng(seed)
    rows = []
    for uid in range(n_users):
        rate = rng.uniform(0.1, 0.8)  # transactions per day
        churn_day = rng.uniform(30, 100) if rng.random() < 0.4 else np.inf
        n = rng.poisson(rate * N_DAYS)
        days = np.sort(rng.uniform(0, N_DAYS, n))
        days = days[days < churn_day]
        for d in days:
            rows.append((uid, START + pd.Timedelta(days=float(d)), float(rng.gamma(2.0, 20.0))))
    return pd.DataFrame(rows, columns=["user_id", "ts", "amount"])


def make_activity_snapshots(txns: pd.DataFrame, n_users: int) -> pd.DataFrame:
    """Daily snapshots at 00:00. A snapshot only uses transactions strictly BEFORE it."""
    snaps = []
    by_user = {u: g for u, g in txns.groupby("user_id")}
    empty = txns.iloc[0:0]
    for day in range(1, N_DAYS + 1):
        snap_ts = START + pd.Timedelta(days=day)
        for uid in range(n_users):
            g = by_user.get(uid, empty)
            g = g[g["ts"] < snap_ts]
            age = (snap_ts - g["ts"]).dt.total_seconds() / 86400
            snaps.append(
                (
                    uid,
                    snap_ts,
                    int((age <= 7).sum()),
                    int((age <= 30).sum()),
                    float(g.loc[age <= 7, "amount"].sum()),
                    float(min(age.min(), 60)) if len(age) else 60.0,
                )
            )
    cols = ["user_id", "feature_ts", "txn_count_7d", "txn_count_30d", "spend_7d", "days_since_last_txn"]
    return pd.DataFrame(snaps, columns=cols)


def make_profiles(n_users: int, seed: int = 1) -> pd.DataFrame:
    """Profile rows are written when a user signs up and again when they upgrade plan."""
    rng = np.random.default_rng(seed)
    rows = []
    for uid in range(n_users):
        signup_offset = int(rng.integers(0, 400))
        signup = START - pd.Timedelta(days=signup_offset)
        rows.append((uid, signup, 0, 0))
        if rng.random() < 0.3:
            up = START + pd.Timedelta(days=float(rng.uniform(0, N_DAYS)))
            rows.append((uid, up, 1, int((up - signup).days)))
    df = pd.DataFrame(rows, columns=["user_id", "feature_ts", "plan_pro", "tenure_days"])
    return df.sort_values(["user_id", "feature_ts"]).reset_index(drop=True)


def make_labels(txns: pd.DataFrame, n_users: int, per_user: int = 6, seed: int = 2) -> pd.DataFrame:
    """Label = 1 if the user makes NO transaction in the HORIZON_DAYS after event_ts."""
    rng = np.random.default_rng(seed)
    by_user = {u: g["ts"].to_numpy() for u, g in txns.groupby("user_id")}
    rows = []
    for uid in range(n_users):
        ts_all = by_user.get(uid, np.array([], dtype="datetime64[ns]"))
        for d in rng.uniform(20, N_DAYS - HORIZON_DAYS - 1, per_user):
            ev = START + pd.Timedelta(days=float(d))
            end = ev + pd.Timedelta(days=HORIZON_DAYS)
            future = ((ts_all > ev.to_datetime64()) & (ts_all <= end.to_datetime64())).sum()
            rows.append((uid, ev, int(future == 0)))
    return pd.DataFrame(rows, columns=["user_id", "event_ts", "churned"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--users", type=int, default=600)
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tx = make_transactions(a.users)
    make_activity_snapshots(tx, a.users).to_csv(out / "activity.csv", index=False)
    make_profiles(a.users).to_csv(out / "profile.csv", index=False)
    make_labels(tx, a.users).to_csv(out / "labels.csv", index=False)
    tx.to_csv(out / "transactions.csv", index=False)
    print(f"wrote 4 files to {out}/ ({len(tx)} transactions)")


if __name__ == "__main__":
    main()
