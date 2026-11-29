# Model card

**Version:** boosted-v1, experiment-v1. **Task:** probability estimation for the UCI next-period default-payment label. **Intended use:** educational evaluation and local ML release engineering.

**Not intended for:** actual lending decisions, credit limits, Canadian borrower assessment, automated approval/decline or business ROI estimates.

## Data and inputs

30,000 historical Taiwan credit-card records, with bill/payment histories April–September 2005. Source: I-Cheng Yeh via UCI, CC BY 4.0, DOI 10.24432/C55S3H. Individual timestamps needed for chronological validation are unavailable.

Nineteen inputs comprise 13 amounts and six repayment categories. ID, age, sex, education and marital status are excluded. Financial inputs can proxy demographics. The sample and target definitions should not be assumed representative of other populations.

## Training and selection

Whole behavioral fingerprints are assigned to four partitions. Training uses 18,126 rows; sigmoid calibration uses 4,463 separate rows. The calibrated boosted candidate beats the fixed logistic baseline on the 2,981-row selection partition by lower log loss. Selection gates pass. The 4,430-row test is evaluated after persisting the decision.

| Test metric | Selected model | 95% grouped bootstrap interval |
|---|---:|---:|
| ROC AUC | 0.7987 | 0.7838–0.8160 |
| Average precision | 0.5818 | 0.5470–0.6191 |
| Brier score | 0.1311 | 0.1242–0.1372 |
| Log loss | 0.4187 | 0.4013–0.4345 |

Prevalence is 983 / 4,430 = 22.19%. Exact scores, the constant baseline, raw probabilities and bins are in `reports/locked-test-evaluation.json`. Individual de-identified prediction rows support independent recomputation.

Sigmoid calibration slightly worsens the proper scores. The fixed calibrated-candidate protocol is retained; the project does not claim probabilities improve merely because calibration was applied. Sparse bins remain visible: the selected model has 17 observations in its 80–90% bin and none in its 90–100% bin.

## Limitations

There is no temporal validation, causal interpretation, fairness certification or observed production drift. Grouping limits one leakage route but does not prove independent borrowers. Bootstrap intervals depend on empirical groups and do not address sample-selection bias. Descriptive Wilson bin intervals are not cluster-adjusted.

Aggregate slices are post-selection exploratory checks. The doubled-credit-limit fixture tests monitoring calculations only, without automatic retraining/release triggers. Serving validates structure, artifact identity and parity; correct engineering cannot establish validity for a new population.
