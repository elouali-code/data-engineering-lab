"""Declarative feature view definitions (the 'registry' of a feature store)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True)
class FeatureView:
    """A group of features that share an entity key, a timestamp and a freshness limit.

    name:        unique view name, used to prefix columns (``name__feature``)
    entity:      join key column
    timestamp:   column holding the time at which the feature values became KNOWN
    features:    feature column names
    ttl:         maximum age of a value that is still considered valid
    """

    name: str
    entity: str
    timestamp: str
    features: tuple[str, ...]
    ttl: timedelta

    def __post_init__(self) -> None:
        if not self.features:
            raise ValueError(f"view {self.name!r} needs at least one feature")
        if self.ttl <= timedelta(0):
            raise ValueError(f"view {self.name!r} needs a positive ttl")
        if self.entity in self.features or self.timestamp in self.features:
            raise ValueError("entity/timestamp columns cannot also be features")

    def qualified(self, feature: str) -> str:
        return f"{self.name}__{feature}"

    def validate_frame(self, df) -> None:
        missing = {self.entity, self.timestamp, *self.features} - set(df.columns)
        if missing:
            raise ValueError(f"view {self.name!r}: missing columns {sorted(missing)}")


ACTIVITY = FeatureView(
    name="activity",
    entity="user_id",
    timestamp="feature_ts",
    features=("txn_count_7d", "txn_count_30d", "spend_7d", "days_since_last_txn"),
    ttl=timedelta(days=3),
)

PROFILE = FeatureView(
    name="profile",
    entity="user_id",
    timestamp="feature_ts",
    features=("plan_pro", "tenure_days"),
    ttl=timedelta(days=365),
)

ALL_VIEWS = (ACTIVITY, PROFILE)
