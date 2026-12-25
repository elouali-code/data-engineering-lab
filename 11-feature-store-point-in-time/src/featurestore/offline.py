"""Offline store: point-in-time correct training-set construction."""
from __future__ import annotations

import pandas as pd

from .definitions import FeatureView


def point_in_time_join(
    labels: pd.DataFrame,
    views: list[FeatureView] | tuple[FeatureView, ...],
    frames: dict[str, pd.DataFrame],
    entity: str = "user_id",
    label_ts: str = "event_ts",
) -> pd.DataFrame:
    """For every label row, attach the latest feature value known AT OR BEFORE label_ts.

    Values older than the view's ttl become NaN (stale features must not be trusted).
    Row order and row count of ``labels`` are preserved.
    """
    out = labels.reset_index(drop=True).copy()
    out[label_ts] = out[label_ts].astype("datetime64[ns]")  # merge_asof needs identical units
    out["_row"] = range(len(out))
    left = out.sort_values(label_ts)
    for view in views:
        feat = frames[view.name]
        view.validate_frame(feat)
        right = feat[[view.entity, view.timestamp, *view.features]].copy()
        right[view.timestamp] = right[view.timestamp].astype("datetime64[ns]")
        right = right.sort_values(view.timestamp)
        age_col = f"_{view.name}_ts"
        right = right.rename(columns={view.timestamp: age_col})
        left = pd.merge_asof(
            left,
            right,
            left_on=label_ts,
            right_on=age_col,
            by=view.entity,
            direction="backward",  # never look into the future
            allow_exact_matches=True,
        )
        stale = (left[label_ts] - left[age_col]) > view.ttl
        for f in view.features:
            left[f] = left[f].astype("float64").mask(stale)
        left = left.rename(columns={f: view.qualified(f) for f in view.features})
        left = left.rename(columns={age_col: f"{view.name}__age_ts"})
    result = left.sort_values("_row").drop(columns="_row").reset_index(drop=True)
    return result


def leaky_join(
    labels: pd.DataFrame,
    views: list[FeatureView] | tuple[FeatureView, ...],
    frames: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    """ANTI-PATTERN kept for teaching: join the most recent value per entity, ignoring time.

    This is what you get from ``df.merge(latest_features, on='user_id')`` and it leaks
    future information into the training set.
    """
    out = labels.reset_index(drop=True).copy()
    for view in views:
        latest = (
            frames[view.name]
            .sort_values(view.timestamp)
            .groupby(view.entity, as_index=False)
            .last()
            .drop(columns=view.timestamp)
            .rename(columns={f: view.qualified(f) for f in view.features})
        )
        out = out.merge(latest, on=view.entity, how="left")
    return out
