# Interview guide

## A conversational explanation

“I built a model-validation workflow using a real public dataset of 30,000 credit-card records. The interesting part was making the evaluation defensible and the release process reliable. I noticed repeated behavioral records, so I grouped identical inputs before splitting. Then I separated training, calibration, selection and final testing.

“I compared logistic regression with gradient boosting. Boosting won under a rule defined in advance. One useful finding was that sigmoid calibration slightly worsened the proper scores, so I show both raw and calibrated evidence.

“I also built strict feature validation, hashed model artifacts, a transactional release registry and rollback tests. I corrupted a model after its cache was warm and verified that scoring failed closed. It is an educational study of Taiwan data from 2005, so I don't present it as a model for Canadian borrowers.”

## Questions to prepare for

**Where did the data come from?** A direct ZIP download from the official UCI repository, containing an XLS workbook. It was not scraped or synthesized. Exact files, licence, timestamp and hashes are included.

**Why not split random rows?** There are 817 excess rows with identical behavioral inputs. Random rows could place those patterns in both train and test. Fingerprint grouping prevents that, without claiming unique borrowers or solving every leakage risk.

**How did you avoid test leakage?** Source validation and stratification read labels by design. Training, calibration and selection use distinct partitions. The selection decision is written before held-out predictions/metrics are evaluated. No hyperparameters were adjusted from test performance.

**Why keep calibration when it got worse?** Calibration must be measured, not assumed. The original protocol compared calibrated candidates. Both versions remain visible; the test set was not used to revise the protocol. A new experiment could compare calibration options on fresh validation data.

**What does AUC near 0.80 mean?** It describes ranking across these historical test labels, not 80% accuracy or correctness of a particular probability. Reliability, Brier and log loss examine complementary aspects.

**How did you quantify uncertainty?** I resampled whole behavioral groups 300 times. Reliability bins show counts and descriptive Wilson intervals, which are not cluster-adjusted. Neither establishes future population validity.

**Why exclude demographics?** They are unnecessary for the technical demonstration and complicate interpretation. They are separate audit attributes. Removing them does not remove proxies or guarantee fairness.

**What happens during a failed release?** The version pointer and event log update in one SQLite transaction. Failure before commit changes neither. Rollback creates a new generation for a previously released, reverified artifact. Stale concurrent writers fail.

**How do you trust model files?** Only this repository's reviewed local builds are supported. Exact bytes are hashed before decoding with a code-owned skops type allowlist. This is not a signing system and cannot defend against replacement of all trusted code and metadata.

**What does the drift result mean?** PSI detects a deliberately doubled selection credit limit against training-only bins. It is a fixture, not observed production drift or demonstrated degradation.

**What next?** Obtain governed data with timestamps and a relevant population, define evaluation criteria with stakeholders, test temporal generalization and calibration alternatives, and add deployment controls appropriate to that environment.

## Job mapping

| Posting responsibility | Project evidence | Boundary |
|---|---|---|
| Probabilistic models and calibration | Logistic/boosted baselines, independent sigmoid fit, reliability/error analysis | One historical vintage |
| Reliable ML systems | Verified artifacts, strict API, transactional release, rollback and parity tests | Local implementation |
| Python and data workflows | Validated source, grouped splits, repeatable training and reports | 30,000 rows; no distributed-scale claim |
| Monitoring/model quality | Proper scores, uncertainty and controlled PSI experiment | No live production traffic |
| Clear technical decisions | Experiment record, model card and runbook | Independent portfolio work |

Explain the code and tradeoffs you understand. The automated browser recording is not evidence of manual analysis work or employer experience.
