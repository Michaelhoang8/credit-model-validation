# Experiment specification

Seed **3502026**, hyperparameters and the selection rule were declared before inspecting model metrics and remain unchanged. Later work added release controls, documentation and explicit LF serialization for portable byte hashes; it did not tune from test results.

## Partition design

A behavioral fingerprint is SHA-256 of the 19 ordered integer inputs. It excludes ID, demographics and target. Identical behavior stays together even when demographics differ. This does not identify unique people or prove independent observations.

`StratifiedGroupKFold(n_splits=20, shuffle=True, random_state=3502026)` assigns whole fingerprints to folds. Source validation and stratification use labels by design. Held-out predictions and metrics do not influence fitting, selection or release gates.

| Partition | Folds | Rows | Behavioral groups | Positive labels | Purpose |
|---|---|---:|---:|---:|---|
| Train | 0–11 | 18,126 | 17,555 | 4,085 | Fit preprocessing and estimators |
| Calibration | 12–14 | 4,463 | 4,362 | 883 | Fit probability mapping |
| Selection | 15–16 | 2,981 | 2,889 | 685 | Choose model and release gates |
| Locked test | 17–19 | 4,430 | 4,377 | 983 | Final comparative evaluation |

All 30,000 records are conserved. There are 29,183 fingerprints, 817 excess duplicate-behavior rows and zero cross-partition fingerprint overlap. Exact proportions vary because groups are indivisible. Calibration prevalence is lower than train/test prevalence; counts remain visible.

## Models and calibration

Thirteen amount fields use `StandardScaler`, fit on training only. Six repayment fields use one-hot encoding with fixed source-code categories −2 through 9. ID and demographic fields never reach the estimators.

Logistic regression uses C=1, lbfgs and 3,000 maximum iterations. Histogram gradient boosting uses 180 iterations, learning rate 0.07, 15 maximum leaf nodes and L2 regularization 5. Early stopping is disabled, avoiding an additional internal validation split.

For each model, raw calibration-partition probabilities are clipped to [0.000001, 0.999999] and transformed to log-odds. A separate logistic regression (C=1,000,000, lbfgs, maximum 1,000 iterations) fits the sigmoid mapping using calibration rows only. The saved coefficient is positive, preserving ranking and therefore ROC AUC.

## Selection and release gates

Choose the **calibrated** model with lower selection log loss. A difference within 0.000001 selects logistic regression. Boosting wins 0.434438 versus 0.439063. Gates require selection log loss below the constant training-prevalence baseline, ROC AUC at least 0.65 and Brier score no greater than 0.22. Both pass; the selected release is boosted.

The decision is persisted and hashed before held-out prediction/metric evaluation. Artifacts bind to that decision hash. A baseline can be released deliberately for the local rollback drill because it passes the same gates; this does not change the experiment winner.

## Uncertainty and interpretation

- Overall intervals use 300 percentile bootstrap draws, sampling behavioral groups with replacement and retaining every row in each sampled group. Seed is fixed. These are within-dataset estimates, not geographic or temporal validation.
- Reliability uses 10 equal-width bins; p=1 belongs to the last. Empty bins have null estimates. Counts reconcile to test rows.
- Bin whiskers are **descriptive Wilson intervals**, treating rows as Bernoulli observations. They are not cluster-adjusted and can be too narrow under dependence. The overall group-bootstrap intervals are a separate calculation.
- Log loss and Brier score combine calibration and discrimination. A lower Brier score alone does not prove improved calibration.
- Aggregate slices are post-selection exploration, without causal, hypothesis-testing or fairness certification claims. Groups below 100 rows or missing a target class are suppressed.

Raw boosted probabilities score slightly better than calibrated probabilities on selection and test. The predeclared protocol remains intact. A future experiment could compare calibration alternatives on fresh validation data while preserving this frozen result.
