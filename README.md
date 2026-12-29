# Home Credit – Credit Risk Model

An end-to-end probability-of-default (PD) model for consumer loan applications, built on the
[Home Credit – Credit Risk Model Stability](https://www.kaggle.com/competitions/home-credit-credit-risk-model-stability)
dataset (1.5M applications over 92 weeks). It covers the whole workflow a credit risk team would run:
SQL feature engineering, out-of-time validation, model selection, calibration, a profit-based decision
policy, reason codes, a fairness check and a model card.

**Headline result:** Gini **0.747** (AUC 0.87) on a 13-week out-of-time holdout of 142,952 applications,
scored once with a frozen model.

---

## The problem

A lender has to decide, at the moment of application, whether to approve a loan. The model estimates
each applicant's probability of default from what is known at that moment: the application itself,
previous applications, credit bureau records, tax-registry data and personal details. The default rate
is low (about 3% before 2020, about 2% after) and the applicant population changes over time, including
a sharp break around COVID. So the model has to **rank** risk well, stay **stable** across weeks, and
give **probabilities** a business can act on.

## Results

| | Value |
|---|---|
| **Holdout Gini** (weeks 79–91, scored once) | **0.747** (KS 0.589, PR-AUC 0.189) |
| Forward-chaining estimate (weeks 39–78) | 0.697 (last fold, weeks 69–78: 0.735) |
| Weekly holdout Gini | 0.677–0.797, no downward trend |
| Score stability (PSI, holdout vs development) | 0.035 |
| Calibration (holdout) | mean PD 2.49% vs observed default rate 2.11% |
| Decision policy (holdout) | approve 97.7%, manual review 2.2%, decline 0.09% |
| Simulated profit vs approving everyone | +1.7% |

![Weekly Gini, validation and holdout](docs/figures/06_weekly_gini_holdout.png)

**Why the holdout beats the validation average:** performance steps up after the COVID break (about
week 70), at the same time as credit bureau data becomes much more complete. The holdout continues that
post-break level and is only +0.012 above the first post-break validation fold. Lesson: after a regime
change, the most recent fold is a better estimate than the average over all folds.

![Holdout calibration](docs/figures/06_holdout_calibration.png)

**Calibration:** the PDs follow the week-to-week movement of the default rate but sit slightly above it,
because the default rate kept falling after the calibration window. The error is a level shift (ranking
is intact) and errs on the cautious side; it costs only 0.11% of profit compared with the best cutoff
in hindsight. A recalibration is the trigger for a v2.

## Architecture

```mermaid
flowchart LR
    A[Kaggle Parquet files] -->|load| B[(PostgreSQL<br/>raw schema)]
    B -->|cleaning views<br/>generated from rules| C[(features schema<br/>clean_*)]
    C -->|SQL aggregations<br/>per table group| D[(features.case_features<br/>one row per application)]
    D --> E[Python: validation,<br/>training, selection]
    E --> F[models/v1<br/>5 fold models + calibration<br/>+ decision policy]
    E --> G[(results schema<br/>experiments, holdout scores,<br/>reasons, fairness)]
    F --> H[Holdout scoring,<br/>reason codes]
    H --> G
    G --> I[Power BI]
```

Everything runs in Docker Compose: a PostgreSQL 17 database and a Python image for the pipeline and
notebooks. One feature path serves training, evaluation and scoring, so there is no train/serve mismatch.

## How the model was built

### 1. Data and validation design
- **Holdout:** weeks 79–91, untouched until the final evaluation and scored exactly once.
- **Forward chaining:** four validation blocks (weeks 39–48, 49–58, 59–68, 69–78), each trained only on
  earlier weeks. Every decision (features, settings, model choice) was made on these blocks.
- **Comparisons:** fold-level differences averaged over three random seeds, because a change of seed alone
  can "win" most weeks. A change is adopted only with a clear gain in at least three of four folds.

### 2. Feature engineering in SQL
- Cleaning views are **generated** from the database catalogue plus a rule file (missing-value codes,
  placeholder dates, impossible values, dates turned into "days before the decision").
- Hand-written SQL aggregates the one-to-many tables (credit bureau contracts, payment histories,
  previous applications, tax records) to one row per application.
- **Leakage controls:** features use only records dated on or before the decision, never read the target
  or the week, and compute no statistics across applicants. Suspicious columns were tested for timing
  leakage (e.g. whether "current" values describe the extraction date).

| Feature group | Gini gain (3-seed average) | Decision |
|---|---|---|
| Cleaned application data (reference) | 0.599 | kept |
| Previous applications | +0.009 | kept |
| Credit bureau (a) | **+0.060** | kept (leak-checked) |
| Credit bureau (b) | +0.001 | not added |
| Person data | +0.009 | kept |
| Tax registry | +0.008 | kept |
| Accounts | −0.001 | not added |
| Ratios across tables | +0.003 | kept |
| **All accepted groups** | **0.688** | |

### 3. Feature selection (450 → 356)
Missing-rate, constant, correlation and information-value filters; removal of protected characteristics
(gender, marital status, number of children, age) and of proxies such as the district column, which was
also overfitting; and removal of features whose distribution drifted over time (CSI, adversarial
validation). Every removal and its reason is recorded in `docs/feature_selection.csv`.

### 4. Model selection: five steps

| Step | Question | Outcome |
|---|---|---|
| 1. Rank | Which model separates good and bad applicants best? | LightGBM ≈ XGBoost (0.691) ≫ WoE scorecard (0.604) |
| 2. Stability | Does it hold up week by week and across periods? | Weekly residual std 0.030; score PSI 0.002; Gini drop 1.5% |
| 3. Practical constraints | Are the drivers sensible and lawful? | SHAP directions checked; no monotonic constraints needed |
| 4. Calibration | Can the scores be read as probabilities? | Platt scaling, close to the identity |
| 5. Cutoff | Which decision rule maximises profit? | Approve if PD ≤ 17.3% |

The chosen model is LightGBM with settings tuned by Optuna (smaller, more regularised trees, +0.0065 Gini
in every fold): five models trained on grouped folds of weeks 0–78 and averaged (`models/v1`).

### Logistic regression vs tree models
A weight-of-evidence (WoE) logistic-regression scorecard is the industry's readable benchmark. With
40 → 120 features its Gini rose from 0.58 to 0.61, still about **0.09 below LightGBM**. The gap comes from
interactions and non-linear effects in payment-history and bureau data that a linear scorecard can only
capture with hand-built bins. XGBoost matched LightGBM but trained 1.8× slower, and blending the two
gained no more than averaging seeds, so the simpler single model was kept.

### 5. Decision policy
With an assumed loss given default of 45% and a 10% margin, a loan loses money on average above a PD of
18.2%. The profit curve on weeks 71–78 puts the best cutoff at **17.3%**, just below that break-even
point; the sensitivity analysis shows the best cutoff tracking break-even across LGD 35–60% and margin
5–15%, a sign of well-calibrated PDs. The next 2% of applicants go to manual review, the top 0.1% are
declined.

![Profit curve](docs/figures/06_profit_curve.png)

## Explanations and reason codes

![Top features by SHAP](docs/figures/06_shap_holdout.png)

SHAP values (TreeSHAP, averaged over the five models) are summed into **nine customer-facing reasons**
(`docs/reason_codes.csv`), such as *"Payment history on previous credit"* or *"Requested loan amount and
terms"*. Each referred or declined applicant gets the reasons that raised their risk most. Feature
importance on the holdout matches training (rank correlation 0.929).

## Fairness

Gender is not a model input; it is used only for this check.

| | Women | Men |
|---|---|---|
| Approval rate | 97.8% | 97.5% |
| Approval rate among applicants who repaid | 98.3% | 98.2% |
| Adverse impact ratio | 1.00 | 0.997 |
| Predicted PD ÷ observed default rate | 1.38 | 0.94 |

Decisions are balanced, but **calibration is not**: women's risk is overstated at every PD level. The gap
was already present before the holdout, so it is structural: leaving gender out keeps it out of decisions
but not out of calibration. Decisions stay balanced only because the cutoff sits in the far tail, so the
check must be repeated before any change to the cutoff. Details in the [model card](docs/model_card.md).

## Limitations

- **No reject inference:** outcomes exist only for applicants the lender approved, so profit figures are
  relative, not a forecast.
- **Regime change:** performance and calibration differ before and after the COVID break; the model
  relies on post-break bureau data coverage.
- **Calibration level** drifted after the calibration window (over-prediction of about 18% on the holdout).
- **Income type**, the strongest feature, is partly related to age; **education** can reflect
  socio-economic background. Both are kept as affordability factors and disclosed.
- Economics (LGD, margin) are assumptions; dataset fields are anonymised.

## How to run

**Requirements:** Docker Desktop, about 40 GB of free disk space, and the competition data from Kaggle.

```powershell
git clone https://github.com/MarkelTyan/home-credit-credit-risk-model-stability.git
cd home-credit-credit-risk-model-stability
copy .env.example .env                      # then set POSTGRES_PASSWORD
# put the Kaggle files in data/raw/ (parquet_files/ and feature_definitions.csv)

docker compose build
docker compose up -d                        # starts PostgreSQL
docker compose run --rm pipeline python -m src.load_raw                  # load the raw tables
docker compose run --rm pipeline python -m src.build_features --all      # cleaning views and features
docker compose run --rm pipeline python -m pytest                        # tests
docker compose --profile dev up -d jupyter  # notebooks at http://localhost:8888
```

The notebooks run in order: `01_eda` → `02_baseline` → `03_features` → `04_selection` → `05_models`
→ `06_evaluation`.

## Repository structure

```
├── data/raw/            Kaggle files (not in Git)
├── sql/
│   ├── init/            schemas, created on the database's first start
│   ├── eda/             exploration and leakage checks
│   ├── features/        aggregation SQL per table group
│   └── results/         experiment tables and comparison queries
├── src/                 database helpers, feature builder, validation, metrics, models, scoring
├── notebooks/           01–06
├── tests/               pytest suite (metrics, validation, data, features, calibration, WoE)
└── docs/                model card, feature list and dictionary, selection log, reason codes, figures
```

## What I learned

- **Validation design decides everything.** Out-of-time folds, a holdout scored once, and seed-averaged
  fold-level comparisons kept every decision honest; a single seed change can look like an improvement.
- **After a regime change, trust the latest fold.** The four-fold average under-predicted holdout
  performance because three folds were pre-break.
- **Ranking and calibration drift separately.** The ranking held on the holdout while the PD level
  drifted, so they need separate monitoring.
- **Fairness through unawareness has limits.** Excluding gender kept decisions balanced, but not
  calibration within groups.
- **Most of the gain came from data, not algorithms.** Credit bureau features added +0.06 Gini; tuning
  added +0.007.

## Next

A scoring API (FastAPI in Docker, with reason codes and request logging) and a Power BI report on the
results tables.
