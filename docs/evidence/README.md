# Captured evidence

These files show the real local application rendering preserved model evaluation reports. They are not generated UI mockups. The recording is an **automated browser walkthrough**, not a claim of manual analysis work.

| Capture | Content |
|---|---|
| [Calibration](calibration.png) | Selected model reliability, sample counts, proper scores and intervals |
| [Raw probabilities](raw-probabilities.png) | Explicit before-calibration comparison |
| [Logistic baseline](logistic-baseline.png) | Baseline reliability and uncertainty |
| [Experiment](experiment.png) | Four partitions, gates and locked-test comparison |
| [Aggregate audit](aggregate-audit.png) | Separate demographic slice and caveats |
| [Release validation](release-validation.png) | Actual local release history, latency and rejected requests |
| [Controlled drift](controlled-drift.png) | Deliberately modified input distribution and bin reconciliation |
| [Source provenance](source-provenance.png) | Official source, vintage, licence and accepted hash |
| [Mobile calibration](mobile-calibration.png) | Working 390px responsive layout |
| [MP4 walkthrough](review-walkthrough.mp4) | Actual navigation, model/toggle changes, bin selection and source dialog |

`scripts/browser_review.py --capture` reproduces the workflow. Screenshot capture waits for chart transitions. All five views are checked for page-level horizontal overflow on mobile. Exact assertions are recorded in `reports/browser-validation.json`; model/API invariants are tested separately.
