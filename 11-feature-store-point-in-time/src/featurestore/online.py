"""Online store: low-latency lookup of the latest feature values per entity."""
from __future__ import annotations

import pandas as pd

from .definitions import FeatureView


class OnlineStore:
    """In-memory key-value store. A real one would be Redis/DynamoDB; the contract is the same."""

    def __init__(self, views: list[FeatureView] | tuple[FeatureView, ...]):
        self._views = {v.name: v for v in views}
        self._data: dict[tuple[str, object], tuple[pd.Timestamp, dict]] = {}

    def materialize(self, view_name: str, frame: pd.DataFrame, end: pd.Timestamp) -> int:
        """Copy the latest value per entity known at or before ``end`` from offline to online.

        Idempotent: running it twice with the same arguments yields the same state, and an
        older value never overwrites a newer one already in the store.
        """
        view = self._views[view_name]
        view.validate_frame(frame)
        known = frame[frame[view.timestamp] <= end]
        latest = known.sort_values(view.timestamp).groupby(view.entity).tail(1)
        written = 0
        for row in latest.itertuples(index=False):
            d = row._asdict()
            key = (view_name, d[view.entity])
            ts = d[view.timestamp]
            current = self._data.get(key)
            if current is not None and current[0] >= ts:
                continue
            self._data[key] = (ts, {f: d[f] for f in view.features})
            written += 1
        return written

    def get_features(self, view_name: str, entity_ids, now: pd.Timestamp) -> pd.DataFrame:
        """Return one row per entity id; missing or expired (ttl) values come back as NaN."""
        view = self._views[view_name]
        rows = []
        for eid in entity_ids:
            hit = self._data.get((view_name, eid))
            if hit is None or now - hit[0] > view.ttl:
                vals = {f: float("nan") for f in view.features}
            else:
                vals = {f: float(v) for f, v in hit[1].items()}
            rows.append({view.entity: eid, **{view.qualified(f): v for f, v in vals.items()}})
        return pd.DataFrame(rows)

    def __len__(self) -> int:
        return len(self._data)
