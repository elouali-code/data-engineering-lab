# 14 — Digits vision robustness

**Level: Intermediate**

## Goal
Compare classical computer-vision pipelines on the bundled 8x8 handwritten digits and look beyond clean accuracy: how do the models behave under **shifts, noise and occlusion**, and how much does **data augmentation** fix? The project teaches that a leaderboard number on clean data says little about robustness.

## Architecture
```
 sklearn digits (bundled, 1797 imgs)
        |  stratified split
        v
 images (n,8,8) --> [features] --> [StandardScaler] --> [PCA?] --> [classifier]
                     RawPixels                                      LogReg / RBF-SVM
                     HOG (numpy, from scratch)
        |                                   ^
        |                                   | augment_training_set (shifts + noise)
        v
 evaluate: k-fold CV | test accuracy | confusion pairs | robustness curves
                                         (shift, gaussian noise, occlusion)
```

## Tech stack
Python 3, NumPy, scikit-learn (Pipeline, SVC, PCA, cross-validation), pytest. No download, no API key.

## How to run
```bash
make install   # numpy, scikit-learn, pytest
make demo      # prints all tables below
make test      # 18 tests
```

## How it works
- `src/vision/data.py` — loads digits, scales pixels to [0, 1], stratified split.
- `src/vision/features.py` — `RawPixels` (flatten) and a from-scratch `HOG` transformer: central-difference gradients, magnitude-weighted unsigned orientation histograms per 4x4 cell, L2 normalisation. Both are sklearn transformers, so cross-validation refits them per fold without leakage.
- `src/vision/augment.py` — `shift` (zero fill, no wrap), `gaussian_noise`, `occlude`, and `augment_training_set` (originals + four 1-px shifts + a noisy copy).
- `src/vision/models.py` — four pipelines: raw+logreg, raw+svm, hog+svm, hog+pca+svm.
- `src/vision/evaluate.py` — CV mean/std, `most_confused` pairs, `robustness_curve`.
- `src/vision/demo.py` — runs everything.

Sample output (seed 0, your numbers should match):

| model | CV | test | shift 1px | noise 0.2 | occlude 3px |
|---|---|---|---|---|---|
| raw+logreg | 0.967 | 0.972 | 0.389 | 0.633 | 0.752 |
| raw+svm | 0.975 | 0.985 | 0.302 | 0.111 | 0.794 |
| hog+svm | 0.936 | 0.930 | 0.822 | 0.670 | 0.626 |
| hog+pca+svm | 0.870 | 0.878 | 0.759 | 0.554 | 0.567 |

Reading it: raw pixels win on clean data but collapse after a **single-pixel shift** (0.30), while HOG keeps 0.82. Augmenting the raw+svm training set with shifts lifts shifted accuracy from 0.30 to 0.99, and HOG from 0.82 to 0.90 — robustness can come from the features *or* from the data. The raw SVM also collapses under noise (0.11): `StandardScaler` stretches near-constant border pixels to unit variance, so tiny noise there becomes a huge signal. On 8x8 images HOG throws away information, so it loses on clean accuracy; on bigger images it usually wins.

## Key concepts to study
- Clean accuracy vs robustness; distribution shift and test-time perturbations.
- HOG: gradients, orientation binning, normalisation; why it is shift-tolerant.
- Pipelines inside cross-validation to avoid leakage.
- Data augmentation as a way to inject invariances.
- Scaling pitfalls (standardising near-constant features).
- Confusion-matrix error analysis (here 9↔3, 8↔5).

## Possible improvements
- Tune C/gamma with nested CV; calibrate probabilities.
- Add rotation/scale augmentation and test-time augmentation.
- Overlapping HOG blocks; bigger dataset (MNIST) and a small CNN baseline.
- Plot the robustness curves; add a confidence interval via bootstrap.

## Interview questions
1. **Why evaluate with perturbations if test accuracy is high?** Test data shares the training distribution; production data drifts (shifts, noise, sensor changes). Perturbation curves expose brittleness the clean metric hides.
2. **Why is HOG more shift-tolerant than raw pixels?** Histograms over cells pool gradient orientations, so small translations move mass within a cell rather than changing the feature vector; raw pixels change position-by-position.
3. **Why put the feature extractor inside the Pipeline?** So each CV fold fits scalers/PCA on its training part only, avoiding leakage, and so the same transform is applied at inference.
4. **Why did the raw SVM collapse under noise?** Standardisation amplifies almost-constant pixels; noise there is scaled to unit variance and dominates the RBF distance.
5. **Augmentation vs invariant features — trade-offs?** Augmentation is generic but multiplies training cost and only covers the transforms you list; invariant features build in assumptions and may lose clean accuracy, as HOG does here.
