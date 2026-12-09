# 02 - Churn model with rigorous evaluation

**Level: Intermediate**

## Goal
Build a customer-churn classifier end to end and, above all, **evaluate it properly**: compare candidates against a naive baseline with cross-validation, choose the decision threshold from business costs on a separate validation set, then report once on a held-out test set (ranking metrics, precision/recall, calibration). Runs locally on generated data: no API key, no download.

## Architecture
```
generate.py ──► data/customers.csv (6000 rows, noise + missing values)
                       │
                       ▼
          split: train 60% │ valid 20% │ test 20%   (stratified)
                       │
   train ──► 5-fold CV of 3 candidates (baseline, logistic, boosting)
                       │  pick best by CV ROC-AUC
                       ▼
   fit best on train ─► threshold = argmin(FN*100 + FP*20) on valid
                       │
                       ▼
   test: ROC-AUC, PR-AUC, Brier, precision/recall, calibration (ECE)
                       │
          models/model.joblib  +  reports/metrics.json
                       │
   evaluate.py ──► scores customers, lists the top-risk ones
```

## Tech stack
Python 3.10+, pandas, NumPy, scikit-learn (Pipeline, ColumnTransformer, HistGradientBoosting), joblib, pytest.

## How to run
```bash
cd 02-churn-model-evaluation
make install     # pip install -r requirements.txt
make data        # generate data/customers.csv
make train       # CV, threshold tuning, test report -> reports/metrics.json
make evaluate    # score customers with the saved model
make test        # 11 tests
```
Typical output: logistic regression wins CV (ROC-AUC ~0.79) over gradient boosting (~0.77) and the baseline (0.50).

## How it works
- `src/churn/generate.py` - draws churn from a known logistic model (contract, tenure, charges, support calls, payment method) with noise and ~3% missing values. Deterministic per seed.
- `src/churn/features.py` - column lists and `build_preprocessor`: median/most-frequent imputation, scaling, one-hot with `handle_unknown="ignore"`. It lives *inside* the Pipeline so it is fit on training folds only (no leakage).
- `src/churn/models.py` - the three candidates; the `DummyClassifier` baseline gives the floor any model must beat.
- `src/churn/metrics.py` - ranking metrics, confusion-matrix metrics at a threshold, cost-based threshold search, calibration table and expected calibration error.
- `src/churn/train.py` - the experiment protocol: split, CV selection, threshold on validation, final report on test, artifact (model + threshold) saved together.
- `src/churn/evaluate.py` - loads the artifact and scores a file.

## Key concepts to study
- Train / validation / test roles: model selection, threshold tuning, final unbiased estimate.
- Data leakage and why preprocessing belongs inside the Pipeline.
- ROC-AUC vs PR-AUC; why accuracy is misleading; Brier score.
- Decision threshold as a business decision (cost of FN vs FP), not 0.5.
- Calibration: `class_weight="balanced"` inflates probabilities, which shows up in ECE.
- A simple model can beat a complex one when the true signal is (near) linear.
- Baselines and reporting CV mean ± std.

## Possible improvements
- Hyperparameter search (nested CV) and probability calibration (`CalibratedClassifierCV`).
- SHAP / permutation importance for explanations.
- Experiment tracking with MLflow, and a drift check on incoming data.
- Serve the model behind a FastAPI endpoint; add a time-based split.

## Interview questions
1. **Why a separate validation set for the threshold?** Tuning on test leaks information and makes the final estimate optimistic; validation is used for choices, test only once for reporting.
2. **Why PR-AUC over accuracy here?** With imbalance accuracy rewards predicting the majority; PR-AUC focuses on the positive class trade-off between precision and recall.
3. **How do you pick the threshold?** Minimise expected cost = FN x cost_fn + FP x cost_fp on validation data; expensive misses push the threshold lower.
4. **What is data leakage and how does this project avoid it?** Using information unavailable at prediction time (e.g. fitting imputers on all data). Preprocessing is inside the Pipeline so CV refits it per fold.
5. **Logistic regression beat boosting - is that a bug?** No: the generated signal is near-linear and the dataset small; boosting adds variance. Always compare against simple baselines before trusting complexity.
