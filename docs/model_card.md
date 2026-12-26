# Model card – Home Credit default risk, `models/v1`

## Model details
- **What it does:** estimates the probability of default (PD) of a loan applicant and assigns a decision band
  (approve / manual review / decline).
- **Type:** LightGBM gradient-boosted trees. Five models from grouped 5-fold training, averaged, then Platt-calibrated
  (a = 0.106, b = 1.056).
- **Inputs:** 356 features (schema contract: `models/v1/features.json`, list in `docs/feature_list.json`).
- **Version:** v1, frozen 26 Dec 2026. Files: `fold_0–4.txt`, `features.json`, `params.json`, `metadata.json`,
  `calibration.json`, `decision.json`. Code commit: `<from metadata.json>`.
- **Context:** portfolio project on the Kaggle "Home Credit – Credit Risk Model Stability" dataset.

## Intended use
- **For:** ranking and pricing-free decision support for consumer loan applications in this dataset's population,
  with reason codes for referred and declined applicants.
- **Not for:** real lending decisions; other countries, products or populations; individual pricing;
  use after a major change in the applicant population or data supply without recalibration and revalidation.

## Data
- 1,526,659 applications, weeks 0–91. **Development:** weeks 0–78. **Holdout:** weeks 79–91
  (142,952 cases, 3,020 defaults), scored once.
- **Sources used:** application and static data, previous applications, credit bureau (a), person (applicant),
  tax registry. **Not used:** credit bureau (b) and account data (no measurable gain); person (2) (empty).
- **Excluded on purpose:** protected attributes (gender, age and similar), the district column (proxy, overfit),
  features with unstable distributions over time. 94 removals with reasons in `docs/feature_selection.csv`.
- **Default rate:** about 3% before the COVID break, falling to 2.35% (weeks 71–78) and 2.11% (holdout).

## Training and validation
- **Forward chaining:** 4 folds (validation weeks 39–48, 49–58, 59–68, 69–78), training only on earlier weeks.
  Early stopping on the last 4 weeks of each training window.
- **Final model:** grouped 5-fold on all development weeks. Settings tuned with Optuna
  (smaller, more regularised trees).
- **Benchmarks** (forward Gini): baseline LightGBM 0.591, logistic regression 0.564,
  80-feature WoE scorecard 0.604 (readable benchmark). The final model scores 0.697.

## Performance

| Measure | Value |
|---|---|
| Forward estimate (4-fold mean) | Gini 0.697 (folds 0.677 / 0.695 / 0.683 / 0.735) |
| Grouped out-of-fold, development | Gini 0.698 |
| **Holdout** | **Gini 0.747**, KS 0.589, PR-AUC 0.189 |
| Holdout weekly Gini | 0.677–0.797, mean 0.739, slope +0.004/week |
| PSI of PD, holdout vs development | 0.035 |

- **Why the holdout is higher:** performance steps up at the COVID break (about week 70), together with fuller
  credit bureau data (e.g. missing share of the closed-contract payment-delay feature: 57% → 33%).
  The holdout is +0.012 above the first post-break fold (weeks 69–78, Gini 0.735).

## Calibration
- Weeks 71–78 (out-of-fold): mean PD 2.35% = observed 2.35%; Brier 0.0206, skill 0.100.
- **Holdout:** mean PD 2.49% vs observed 2.11%, a **level over-prediction of about 18%** (similar ratio in every
  PD band, so ranking is intact). Brier 0.0187, skill 0.095.

## Decision policy
- Economics (assumed): loss given default 45%, margin 10%, exposure = loan amount. Break-even PD 18.2%.
- **Approve if PD ≤ 17.3%; manual review up to the next 2% of applicants; decline above.** Chosen on weeks 71–78
  by realised profit; cutoffs tracked break-even across LGD 35–60% and margin 5–15%.
- **Holdout:** approve 97.7% (default rate 1.6%), review 2.2% (22.7%), decline 0.09% (59.1%).
  Profit +1.7% over approving everyone. The hindsight-best cutoff would have earned only 0.11% more.

## Explanations
- TreeSHAP, averaged over the five models. Holdout importance matches training importance (Spearman 0.929).
- Top drivers: income type, share of months with payment delays, age of active bureau contracts, loan term,
  product and request type, number of applicants sharing the phone number, outstanding debt, tax-registry income.
- **Reason codes:** 9 customer-facing reasons (`docs/reason_codes.csv`); top 4 risk-raising reasons per referred or
  declined case. Top reason on the holdout: payment history 79%, loan amount and terms 13%, "other" 0.3%.

## Fairness (gender, holdout; gender is not a model input)

| | Women | Men |
|---|---|---|
| Share of applicants | 64.9% | 35.1% |
| Observed default rate | 1.73% | 2.82% |
| PD ÷ observed | 1.38 | 0.94 |
| Gini | 0.751 | 0.737 |
| Approval rate | 97.8% | 97.5% |
| Approval rate among non-defaulters | 98.3% | 98.2% |
| Adverse impact ratio | 1.00 | 0.997 |

- Decisions are balanced at the current cutoff. **Calibration differs:** women's risk is overstated and men's is
  understated, at every PD level (structural, already present in weeks 71–78: 1.23 vs 0.77).
- Balanced decisions depend on the cutoff being in the far tail; **recheck before any change to the cutoff.**

## Limitations and risks
- **No reject inference:** outcomes exist only for applicants the lender approved; profit is relative, not a forecast.
- **Regime change:** performance and calibration differ before and after the COVID break. The model relies on
  post-break data coverage; a drop in bureau data supply would lower performance.
- **Calibration level** drifted after the calibration window (over-prediction of about 18% on the holdout).
- **Gender calibration gap** (see Fairness).
- **Income type** is the strongest feature and partly related to age; **education** is used as a feature and can
  reflect socio-economic background. Both kept as affordability factors and disclosed here.
- **Data changes to watch:** loan term missing twice as often in the holdout (2.1% → 4.6%); goods price missing
  more and more often (13.6% → 21.6%).
- Feature selection and tuning decisions (Phases 4–5) used single-seed comparisons; a 3-seed confirmation is pending.
- Dataset fields are anonymised; feature meanings come from the dataset's documentation and may be imprecise.

## Monitoring (proposed)

| What | How often | Action threshold |
|---|---|---|
| PSI of PD and of the top 20 features | monthly | investigate at 0.1, act at 0.25 |
| Missing share of key features (bureau, tax, loan term, price) | monthly | change of more than 5 pp |
| Mean PD vs observed default rate (matured loans) | quarterly | ratio outside 0.9–1.1 for 2 quarters → refit Platt intercept (v2) |
| Weekly Gini (matured loans) | quarterly | below 0.65 for 4 weeks → review or retrain |
| Gender: PD ÷ observed, adverse impact ratio | quarterly and at every cutoff change | AIR below 0.9, or approval among non-defaulters differing by more than 1 pp |