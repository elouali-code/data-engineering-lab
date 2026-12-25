# 11 – Feature store with point-in-time joins

![Level](https://img.shields.io/badge/Level-Intermediate-orange)

**Level: Intermediate**

## Goal

Understand the core idea of a feature store by building a miniature one:

1. declare **feature views** (entity, timestamp, features, TTL),
2. build **training sets** with a *point-in-time correct* join (no future leakage),
3. **materialize** the latest values into an online store and serve them,
4. prove that online and offline values agree (training/serving consistency),
5. measure how much a naive "latest value" join inflates model quality.

Everything runs locally on generated data: no paid service, no API key.

## Architecture

```
 transactions ──► daily snapshots ─┐                       ┌─► point_in_time_join ─► training set ─► model
 (raw events)     (activity view)  ├─► OFFLINE STORE ──────┤
 profile updates (profile view) ───┘   (history, CSV)      └─► materialize(end) ─► ONLINE STORE ─► get_features(now)
                                                                                  (latest per entity, TTL)
 labels (user_id, event_ts, churned) ──────────────────────► point_in_time_join
```

## Tech stack

Python 3.10+, pandas (`merge_asof`), scikit-learn (logistic regression, AUC), pytest.

## How to run

```bash
cd 11-feature-store-point-in-time
make install   # pip install -r requirements.txt
make data      # generate CSVs in data/ (git-ignored, ~5 MB)
make demo      # leaky vs point-in-time AUC, then online serving
make test      # 17 tests
```

Typical demo output:

```
leaky train, leaky eval (reported, misleading): AUC=0.989
leaky train, real-world eval                  : AUC=0.910
point-in-time train, real-world eval          : AUC=0.950
```

The leaky pipeline *reports* 0.989 but would deliver 0.910 in production; the correct
pipeline reports an honest number and is also a better model.

## How it works

| File | Role |
|------|------|
| `src/featurestore/definitions.py` | `FeatureView` dataclass (validated) plus the two views `activity` (TTL 3 d) and `profile` (TTL 365 d). |
| `src/featurestore/generate.py` | Synthetic transactions, daily feature snapshots (each uses only transactions **before** the snapshot), profile updates and labels ("no transaction in the next 14 days"). |
| `src/featurestore/offline.py` | `point_in_time_join` (backward `merge_asof` per view, TTL masking, row order preserved) and `leaky_join`, the anti-pattern kept for comparison. |
| `src/featurestore/online.py` | `OnlineStore`: idempotent `materialize(view, frame, end)` that never overwrites a newer value, and `get_features` that applies TTL. |
| `src/featurestore/demo.py` | Trains the same logistic regression on both training sets and prints AUCs, then serves features online. |
| `tests/test_featurestore.py` | Unit tests for each rule plus an online/offline parity test and a hand-recomputed snapshot check. |

Key design decisions:

- A feature row's timestamp is the time the value became **known**, not the time it describes.
- The join direction is `backward` with exact matches allowed: a feature stamped at `t` is usable by an event at `t`.
- Stale values become `NaN` rather than silently wrong; the model sees "missing".
- Evaluation always uses point-in-time features, because that is what production serves.

## Key concepts to study

- Training/serving skew and why feature stores exist
- Point-in-time correctness, label leakage, event time vs processing time
- Offline store vs online store; materialization (backfill vs incremental)
- Feature TTL / freshness and missing-value handling
- `pandas.merge_asof` semantics (`by`, `direction`, `allow_exact_matches`, sorted keys, matching dtypes)
- Idempotent writes in the online store

## Possible improvements

- Store the offline side in Parquet/DuckDB and the online side in Redis.
- Compute features on the fly with window functions instead of precomputed snapshots.
- Add feature versioning and a registry with owners and lineage.
- Add on-demand features (computed at request time) and a skew monitor comparing online vs offline distributions.
- Support multiple entities (composite keys) and a `created_ts` column to resolve late-arriving corrections.

## Interview questions

1. **What is point-in-time correctness?** Each training row must only use feature values that were known at the row's event time; otherwise future information leaks into training and metrics are inflated.
2. **Why not just join the latest feature value per entity?** For historical labels the latest value comes from after the event, e.g. "no activity in the last 7 days" computed after the user already churned. Offline metrics look great, production performance collapses.
3. **What is training/serving skew and how does a feature store reduce it?** Features computed by different code paths offline and online diverge. A shared definition and materialization from the same offline data (checked here by the parity test) keeps them consistent.
4. **Why do features need a TTL?** A value that is too old no longer describes the entity (a 7-day count from 3 weeks ago). Returning NaN makes staleness explicit and lets the model or the caller handle it.
5. **Why must materialization be idempotent and monotonic?** Jobs are retried and backfills run out of order. Re-running must not change state, and an older value must never overwrite a newer one, otherwise serving would regress.
