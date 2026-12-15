# 05 - NLP Ticket Classifier

**Level: Intermediate**

## Goal
Route customer-support tickets to the right team (`billing`, `technical`, `account`, `shipping`, `feature_request`) with a classical NLP pipeline, and learn how to **compare models fairly**, **avoid leakage** and **analyse errors**. Everything runs locally on generated data: no API key, no download.

## Architecture
```
 generate.py            train.py                                   evaluate.py / predict.py
 (templates + noise) -> split (stratified 80/20) -> CV on train: 4 candidate pipelines
        |                                                |
   data/tickets.csv                      pick best macro-F1 (tie -> lower std)
                                                         |
                          refit best on train -> score ONCE on test -> models/model.joblib
                                                                       reports/metrics.json
```
Each candidate is one sklearn `Pipeline`: `normalize -> TF-IDF (+char n-grams) -> classifier`.

## Tech stack
Python 3.10+, pandas, scikit-learn, joblib, pytest.

## How to run
```bash
make install   # pip install -r requirements.txt
make data      # generate 3000 synthetic tickets
make train     # cross-validate 4 models, fit the best, write reports/metrics.json
make evaluate  # per-class metrics, confusion matrix, top terms, misclassified tickets
make predict   # classify an example ticket
make test      # 13 pytest tests
```
Typical result: baseline macro-F1 0.08, TF-IDF models ~0.97 in CV, ~0.99 on the held-out set.

## How it works
- `src/tickets/generate.py`: builds tickets from per-category phrase templates, then adds the realism that makes evaluation meaningful: shared filler sentences, keywords borrowed from other categories, typos, ALL-CAPS tickets and 2% flipped labels (annotation errors). Seeded, so deterministic.
- `src/tickets/preprocess.py`: lowercases and masks URLs, emails and numbers with placeholder tokens (cuts vocabulary noise, keeps the "a number was here" signal).
- `src/tickets/models.py`: the candidates: majority-class baseline, TF-IDF words (1-2 grams) + LogisticRegression, + LinearSVC, and word+char n-grams (`char_wb`, robust to typos) via `FeatureUnion`.
- `src/tickets/train.py`: stratified split, 5-fold stratified CV **on the training part only**, model selection on macro-F1, a single final test score.
- `src/tickets/evaluate.py`: classification report, confusion matrix, highest-weight terms per class, list of misclassified tickets.
- `src/tickets/predict.py`: inference helper with confidence from `predict_proba`.
- `tests/`: preprocessing, generator determinism, stratified split, "beats baseline", tie-breaking, joblib roundtrip, typo robustness, error-analysis helpers.

Reading the error analysis: most of the ~1% misclassified test tickets are the **injected wrong labels** (e.g. a "change my email" ticket labelled billing). The model is right and the label is wrong - a classic reason why accuracy ceilings are set by label quality, not by model choice.

## Key concepts to study
- TF-IDF, sublinear TF, n-grams, `min_df`; char vs word n-grams.
- Pipelines and data leakage: fitting the vectoriser inside each CV fold.
- Baselines (`DummyClassifier`) as a sanity floor.
- Accuracy vs macro-F1 on imbalanced classes; precision/recall per class; confusion matrix.
- Stratified splits and CV; keeping the test set for a single final score.
- Model selection with variance (std across folds), not only mean.
- Interpreting linear models via coefficients; label noise.

## Possible improvements
- Add a probability calibration step and a "send to human" threshold on low confidence.
- Try sentence embeddings (e.g. small transformer) and compare cost/accuracy.
- Hyper-parameter search (`GridSearchCV`) with nested CV.
- Multi-label tickets, class weights for rare categories.
- Detect label errors automatically (confident learning) and re-train.
- Serve the model behind a FastAPI endpoint, add drift monitoring on vocabulary.

## Interview questions
1. **Why fit TF-IDF inside the pipeline rather than before splitting?** Fitting on all data lets IDF statistics from validation/test texts leak into training; inside a pipeline it is re-fitted on each training fold.
2. **Why macro-F1 rather than accuracy here?** Classes are imbalanced; macro-F1 weights every class equally so a model ignoring the rare class is penalised.
3. **When do character n-grams help?** With typos, morphology variants and short noisy text, since partial words still overlap with known n-grams.
4. **Your CV score is 0.97 and test is 0.99. Is something wrong?** Not necessarily: the gap is within fold variance on 600 samples; suspicious would be test much *higher* with large data or CV much higher than test (overfitting to CV by repeated tuning).
5. **The model plateaus at ~98%. What next?** Inspect misclassified examples first: if they are mislabeled, fix labels rather than the model; otherwise add features or a stronger model.
