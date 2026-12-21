# 09 - MLOps loop: model registry, drift detection, champion/challenger

**Level: Advanced**

## Goal
Simulate the full life of a production model: monitor live traffic for **data drift** and **performance decay**, retrain a **challenger** when triggered, and promote it through a **model registry** only if it passes explicit gates. Everything runs locally on generated data, with no API key and no paid service.

## Architecture
```
            +-------------------+
 new window |  monitor.py       |  PSI + KS per feature, AUC vs baseline
 (X, y) --> |  drift + perf     |--- no trigger --> keep champion
            +---------+---------+
                      | trigger
                      v
            +-------------------+     recent labelled data
            |  training.py      | <-- (train set + holdout)
            |  challenger       |
            +---------+---------+
                      v
            +-------------------+   gates: min gain, AUC floor, Brier tolerance
            |  promotion.py     |-- reject --> registry: archived
            +---------+---------+
                      | promote
                      v
            +-------------------+
            |  registry.py      |  v1 v2 v3...  none>staging>production>archived
            |  (files + index)  |  rollback = pointer move
            +-------------------+
```

## Tech stack
Python 3.11+, NumPy, scikit-learn (logistic regression, gradient boosting), joblib, pytest. PSI and the KS test are implemented from scratch.

## How to run
```bash
cd 09-mlops-drift-registry
make install
make demo     # runs a 7-period scenario, prints the decision log, writes reports/run.json
make test     # 20 tests
```
Sample output (seed 0):
```
per  drift    AUC    action prod  triggers
  0     ok  0.714      none v1
  2   warn  0.740      none v1
  3  alert  0.755  rejected v1   data_drift:age,income,usage,plan
  5  alert  0.388  promoted v4   data_drift:...;performance_drop:0.301
  6     ok  0.674      none v4
```

## How it works
- `src/mlops/data.py` - generator with two knobs: `covariate_shift` (P(X) moves) and `concept_shift` (P(y|X) changes: the usage effect flips sign).
- `src/mlops/drift.py` - PSI (numeric binned on reference quantiles, and categorical), two-sample KS statistic with an asymptotic p-value, and a per-feature report (`ok` < 0.10 <= `warn` < 0.25 <= `alert`).
- `src/mlops/monitor.py` - two triggers: input drift (no labels needed) and AUC drop versus the champion's registered baseline (needs delayed labels).
- `src/mlops/training.py` - pipelines and metrics (AUC, Brier, accuracy).
- `src/mlops/promotion.py` - champion/challenger gates evaluated on the **same** holdout.
- `src/mlops/registry.py` - file-based registry: versioned artifacts, metadata, lineage (`parent`), reference data for later drift checks, a single production pointer, history, atomic index writes, rollback.
- `src/mlops/loop.py` - orchestrates all of the above over a scenario: stable, gradual covariate drift, then concept drift.

What the demo teaches:
1. Periods 0-2 stay quiet: no retraining on noise.
2. Periods 3-4 show strong covariate drift, but the model still works. The challenger does not beat the champion, so it is **rejected**. Drift does not always mean a worse model.
3. Period 5 shows concept drift. AUC falls below 0.5, a gradient-boosting challenger wins, and it is promoted as v4.
4. Period 6 shows the new champion's reference data matches live traffic again, so drift returns to `ok`.

## Key concepts to study
- Covariate shift vs concept drift vs label shift; why each needs different detection.
- PSI: formula, binning choice, thresholds, epsilon smoothing; KS test and its sensitivity to large samples.
- Delayed labels: drift monitors are leading indicators, performance monitors are lagging.
- Registry stages, lineage, immutability of versions, rollback.
- Champion/challenger evaluation: same data, minimum gain, calibration check.
- Training/serving skew and why the reference distribution is stored with the model.

## Possible improvements
- Per-feature PSI thresholds and multiple-testing correction on KS p-values.
- Shadow deployment and canary traffic splits before promotion.
- Rolling baselines and an alert-fatigue budget (cooldown between retrains).
- Swap the file registry for MLflow; schedule the loop with Airflow or cron.
- Add prediction drift (score distribution) and label-delay modelling.

## Interview questions
1. **Difference between data drift and concept drift?** Data (covariate) drift: P(X) changes. Concept drift: P(y|X) changes. The first can be detected without labels; the second usually only shows up in performance metrics.
2. **Why was the challenger rejected in periods 3-4 despite strong drift?** The champion still performed well on the shifted data, so the challenger did not meet the minimum-gain gate. Retraining has a cost and risk, so drift should trigger evaluation, not automatic deployment.
3. **How is PSI computed and how do you read it?** Sum over bins of (cur% - ref%) * ln(cur% / ref%). Below 0.1 is stable, 0.1-0.25 is moderate, above 0.25 is significant. Bins come from reference quantiles, and a small epsilon avoids log(0).
4. **Why compare on the same holdout and check Brier score?** Different holdouts make the comparison unfair. AUC only measures ranking, so a model can win AUC and still be badly calibrated, which breaks threshold-based decisions.
5. **How does rollback work and why is it cheap?** Versions are immutable artifacts and production is just a pointer in the index. Rollback re-points to the previous version and archives the current one, with no retraining or redeploy of artifacts.
