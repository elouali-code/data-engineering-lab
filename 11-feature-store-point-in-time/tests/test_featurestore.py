from datetime import timedelta

import numpy as np
import pandas as pd
import pytest

from featurestore.definitions import FeatureView
from featurestore.generate import (
    make_activity_snapshots,
    make_labels,
    make_profiles,
    make_transactions,
)
from featurestore.offline import leaky_join, point_in_time_join
from featurestore.online import OnlineStore

T0 = pd.Timestamp("2026-01-10")

VIEW = FeatureView("v", "user_id", "feature_ts", ("x",), timedelta(days=2))


def frame(rows):
    return pd.DataFrame(rows, columns=["user_id", "feature_ts", "x"])


def labels(rows):
    return pd.DataFrame(rows, columns=["user_id", "event_ts", "churned"])


# ---------- definitions ----------
def test_view_validation():
    with pytest.raises(ValueError):
        FeatureView("a", "id", "ts", (), timedelta(days=1))
    with pytest.raises(ValueError):
        FeatureView("a", "id", "ts", ("f",), timedelta(0))
    with pytest.raises(ValueError):
        FeatureView("a", "id", "ts", ("id",), timedelta(days=1))


def test_validate_frame_reports_missing_columns():
    with pytest.raises(ValueError, match="missing"):
        VIEW.validate_frame(pd.DataFrame({"user_id": [1]}))


# ---------- offline point-in-time ----------
def test_pit_picks_latest_value_at_or_before_event():
    f = frame([(1, T0, 1.0), (1, T0 + timedelta(days=1), 2.0), (1, T0 + timedelta(days=2), 3.0)])
    lab = labels([(1, T0 + timedelta(days=1, hours=5), 0)])
    out = point_in_time_join(lab, [VIEW], {"v": f})
    assert out.loc[0, "v__x"] == 2.0


def test_pit_never_uses_future_values():
    f = frame([(1, T0 + timedelta(days=1), 99.0)])
    lab = labels([(1, T0, 0)])
    out = point_in_time_join(lab, [VIEW], {"v": f})
    assert np.isnan(out.loc[0, "v__x"])


def test_pit_exact_timestamp_match_is_allowed():
    f = frame([(1, T0, 7.0)])
    out = point_in_time_join(labels([(1, T0, 0)]), [VIEW], {"v": f})
    assert out.loc[0, "v__x"] == 7.0


def test_pit_ttl_expires_stale_values():
    f = frame([(1, T0, 5.0)])
    fresh = point_in_time_join(labels([(1, T0 + timedelta(days=2), 0)]), [VIEW], {"v": f})
    stale = point_in_time_join(labels([(1, T0 + timedelta(days=2, seconds=1), 0)]), [VIEW], {"v": f})
    assert fresh.loc[0, "v__x"] == 5.0
    assert np.isnan(stale.loc[0, "v__x"])


def test_pit_isolates_entities_and_preserves_row_order():
    f = frame([(1, T0, 1.0), (2, T0, 2.0)])
    lab = labels([(2, T0 + timedelta(hours=3), 1), (1, T0 + timedelta(hours=1), 0), (3, T0, 0)])
    out = point_in_time_join(lab, [VIEW], {"v": f})
    assert list(out["user_id"]) == [2, 1, 3]
    assert out["v__x"].tolist()[:2] == [2.0, 1.0]
    assert np.isnan(out.loc[2, "v__x"])
    assert len(out) == len(lab)


def test_pit_handles_mixed_datetime_units():
    f = frame([(1, T0, 1.0)])
    f["feature_ts"] = f["feature_ts"].astype("datetime64[us]")
    lab = labels([(1, T0 + timedelta(hours=1), 0)])
    assert point_in_time_join(lab, [VIEW], {"v": f}).loc[0, "v__x"] == 1.0


def test_leaky_join_returns_future_value_pit_does_not():
    f = frame([(1, T0, 1.0), (1, T0 + timedelta(days=30), 100.0)])
    lab = labels([(1, T0 + timedelta(hours=1), 0)])
    assert leaky_join(lab, [VIEW], {"v": f}).loc[0, "v__x"] == 100.0
    assert point_in_time_join(lab, [VIEW], {"v": f}).loc[0, "v__x"] == 1.0


# ---------- online ----------
def test_online_materialize_and_get():
    store = OnlineStore([VIEW])
    f = frame([(1, T0, 1.0), (1, T0 + timedelta(days=1), 2.0), (2, T0, 5.0)])
    assert store.materialize("v", f, T0 + timedelta(days=1)) == 2
    out = store.get_features("v", [1, 2, 3], T0 + timedelta(days=1))
    assert out["v__x"].iloc[0] == 2.0
    assert out["v__x"].iloc[1] == 5.0
    assert np.isnan(out["v__x"].iloc[2])


def test_online_materialize_respects_end_and_is_idempotent():
    store = OnlineStore([VIEW])
    f = frame([(1, T0, 1.0), (1, T0 + timedelta(days=5), 9.0)])
    store.materialize("v", f, T0 + timedelta(days=1))
    assert store.materialize("v", f, T0 + timedelta(days=1)) == 0
    assert store.get_features("v", [1], T0).loc[0, "v__x"] == 1.0
    store.materialize("v", f, T0 + timedelta(days=5))
    assert store.get_features("v", [1], T0 + timedelta(days=5)).loc[0, "v__x"] == 9.0


def test_online_never_overwrites_with_older_value():
    store = OnlineStore([VIEW])
    f = frame([(1, T0, 1.0), (1, T0 + timedelta(days=1), 2.0)])
    store.materialize("v", f, T0 + timedelta(days=1))
    store.materialize("v", f, T0)  # backfill of an older window
    assert store.get_features("v", [1], T0 + timedelta(days=1)).loc[0, "v__x"] == 2.0


def test_online_ttl():
    store = OnlineStore([VIEW])
    store.materialize("v", frame([(1, T0, 1.0)]), T0)
    assert store.get_features("v", [1], T0 + timedelta(days=2)).loc[0, "v__x"] == 1.0
    assert np.isnan(store.get_features("v", [1], T0 + timedelta(days=3)).loc[0, "v__x"])


# ---------- generated data & parity ----------
@pytest.fixture(scope="module")
def world():
    n = 40
    tx = make_transactions(n, seed=3)
    return {
        "n": n,
        "tx": tx,
        "activity": make_activity_snapshots(tx, n),
        "profile": make_profiles(n),
        "labels": make_labels(tx, n, per_user=3),
    }


def test_snapshot_uses_only_past_transactions(world):
    """Recompute a snapshot by hand from raw transactions: guards against future leakage."""
    snap = world["activity"]
    row = snap[(snap.user_id == 5)].iloc[40]
    past = world["tx"][(world["tx"].user_id == 5) & (world["tx"].ts < row.feature_ts)]
    age = (row.feature_ts - past.ts).dt.total_seconds() / 86400
    assert row.txn_count_7d == (age <= 7).sum()
    assert row.txn_count_30d == (age <= 30).sum()


def test_label_definition(world):
    tx, lab = world["tx"], world["labels"]
    r = lab.iloc[0]
    fut = tx[(tx.user_id == r.user_id) & (tx.ts > r.event_ts) & (tx.ts <= r.event_ts + pd.Timedelta(days=14))]
    assert r.churned == int(len(fut) == 0)


def test_online_offline_parity(world):
    """Serving at time T must return exactly what the training join would have used at T."""
    from featurestore.definitions import ACTIVITY, PROFILE

    now = pd.Timestamp("2026-03-01 12:00")
    ids = list(range(world["n"]))
    lab = pd.DataFrame({"user_id": ids, "event_ts": now, "churned": 0})
    frames = {"activity": world["activity"], "profile": world["profile"]}
    offline = point_in_time_join(lab, [ACTIVITY, PROFILE], frames)
    store = OnlineStore([ACTIVITY, PROFILE])
    for v in (ACTIVITY, PROFILE):
        store.materialize(v.name, frames[v.name], now)
        online = store.get_features(v.name, ids, now)
        for f in v.features:
            col = v.qualified(f)
            np.testing.assert_allclose(online[col].to_numpy(), offline[col].to_numpy(), equal_nan=True)


def test_leaky_features_beat_pit_on_training_set_signal(world):
    """The leak is real: the leaky 'days since last txn' separates labels better than the honest one."""
    from featurestore.definitions import ACTIVITY

    frames = {"activity": world["activity"]}
    lab = world["labels"]
    col = "activity__days_since_last_txn"
    leaky = leaky_join(lab, [ACTIVITY], frames)
    pit = point_in_time_join(lab, [ACTIVITY], frames)
    gap_leaky = abs(leaky.groupby("churned")[col].mean().diff().iloc[-1])
    gap_pit = abs(pit.groupby("churned")[col].mean().diff().iloc[-1])
    assert gap_leaky > gap_pit
