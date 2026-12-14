# Credit Model Validation

A reproducible ML evaluation and release workflow built around **30,000 real credit-card records** from the UCI Machine Learning Repository. It separates training, calibration, model selection and test evaluation, then serves a verified model through a strict local probability API.

The project is mapped to [Affirm's Machine Learning Engineer II (ROA + LTV ML) role in Canada](https://job-boards.greenhouse.io/affirm/jobs/8033261003). It demonstrates the posting's probabilistic modeling, calibration, Python and reliable ML systems requirements. This is independent educational work with historical Taiwan data, not employer work or a Canadian lending model.

![Calibration curve: predicted versus observed default rate, with confidence whiskers](docs/evidence/readme-hero.png)

<sub>[Full screen](docs/evidence/calibration.png)</sub>

[Watch the actual browser walkthrough](docs/evidence/review-walkthrough.mp4) · [Experiment design](docs/experiment.md) · [Model card](docs/model-card.md) · [Interview guide](docs/interview-guide.md)

## What is implemented

- Original licensed XLS snapshot, exact source hashes and a deterministic split manifest. **817 duplicate-behavior rows stay with their matching group**, preventing behavioral duplicates crossing partitions.
- Logistic regression and histogram gradient boosting, training-only preprocessing and separate sigmoid calibration. Selection is recorded before held-out predictions and metrics are evaluated.
- Reliability bins with counts, raw/calibrated comparisons, 300 behavioral-group bootstrap draws, aggregate error analysis and an explicitly controlled drift fixture.
- Verified `skops` artifacts, a fixed reviewed type allowlist, strict 19-feature contracts and training/serving parity checks. No pickle loader or silent fallback.
- SQLite release registry with immutable version registrations, optimistic generation checks, transactional event history and verified rollback to previously released versions.
- Actual HTTP rejection/recovery tests, desktop/mobile browser checks and a clean-room refit from the preserved source.

## Results

The predeclared rule chose the calibrated boosted model using **selection-split log loss**, 0.4344 versus logistic regression's 0.4391. The 4,430-row locked test was then evaluated:

| Model | Probabilities | ROC AUC | Brier score | Log loss |
|---|---|---:|---:|---:|
| Logistic regression | Raw | 0.7801 | 0.1341 | 0.4316 |
| Logistic regression | Calibrated | 0.7801 | 0.1351 | 0.4335 |
| Gradient boosting | Raw | 0.7987 | 0.1301 | 0.4162 |
| **Gradient boosting** | **Calibrated; selected** | **0.7987** | **0.1311** | **0.4187** |

**Calibration did not improve proper scores in this experiment.** The fixed sigmoid step slightly worsened Brier score and log loss. Both versions remain visible; test results were not used to change the experiment or choose a different release.

The selected model's ROC AUC interval is 0.7838–0.8160 using 300 grouped bootstrap draws. These are descriptive within-dataset estimates. Grouping does not prove statistical independence, and this single historical vintage cannot establish future or Canadian performance.

## Run locally

Python 3.13 is the tested runtime. The accepted source, model artifacts and reports are included, so execution makes no dataset/API calls.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m model_lab serve --port 8791
```

Open **http://127.0.0.1:8791**. On macOS/Linux use `.venv/bin/python` instead. Stop with Ctrl+C.

```powershell
.venv\Scripts\python -m unittest discover -s tests -v
.venv\Scripts\python scripts/verify_rebuild.py
.venv\Scripts\python -m model_lab validate-service
.venv\Scripts\python -m model_lab review
```

`verify_rebuild.py` refits both models in a temporary directory, compares all 8,860 held-out prediction rows, the split bytes and the selection outcome, and leaves registered artifacts unchanged. `train` is available for a fresh unregistered workspace; it refuses to overwrite a workspace with a release registry. See the [runbook](docs/runbook.md) for prediction requests, release commands, browser capture and recovery.

## Inspect without running

| Evidence | What to inspect |
|---|---|
| [Experiment configuration](config/experiment.json) | Fixed seed, hyperparameters, split allocation and gates |
| [Source manifest](data/source-manifest.json) | Direct download URL, timestamp, exact bytes, licence and SHA-256 |
| [Split manifest](data/derived/splits.csv) | Source ID, behavioral fingerprint, fold and partition |
| [Selection decision](reports/selection-decision.json) | Decision made without test metrics |
| [Locked-test evaluation](reports/locked-test-evaluation.json) | All scores, reliability bins and uncertainty |
| [Held-out predictions](reports/locked-test-predictions.csv) | Recompute metrics independently |
| [Service validation](reports/service-validation.json) | Actual local requests, latency, rejected inputs and release events |
| [Rebuild verification](reports/rebuild-validation.json) | Complete refit and prediction parity |
| [Screenshots and recording](docs/evidence/README.md) | Actual browser captures and what each shows |

## Data and scope

**Yeh, I. (2009). Default of Credit Card Clients [Dataset]. UCI Machine Learning Repository. [DOI: 10.24432/C55S3H](https://doi.org/10.24432/C55S3H).** Distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The bill/payment histories cover April–September **2005**, with amounts in New Taiwan dollars. The next-period target is the publisher's label; individual outcome dates are not supplied. See [data provenance](docs/data-provenance.md).

ID, sex, age, education and marital status are excluded from model inputs. Demographics are retained separately for aggregate audit only. Exclusion does not remove proxy effects or demonstrate fairness. The service returns probabilities, without approval/decline decisions, cost thresholds or ROI estimates.

Source data are authentic. The doubled-credit-limit drift fixture and artifact corruption/rollback drills are deliberate tests, documented separately. Screenshots and the recording show automated interaction with the actual local UI. Code is [MIT licensed](LICENSE); source data and their derivatives retain their [CC BY 4.0 attribution](DATA-LICENSE.md).
