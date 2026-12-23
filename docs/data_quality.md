# Data quality

Findings from the data-quality checks in `notebooks/01_eda.ipynb`.
Queries: `sql/eda/07`–`16`. Shares are of non-empty rows unless stated otherwise.

## How the checks were done

- **Column profile** (`07_column_profile.sql`): missing values, distinct values and most common
  value of every column, from PostgreSQL's sampled statistics (`pg_stats`).
- **Placeholder codes** (`08_value_share.sql`): share of a suspected code in every column.
- **Numeric and date profiles** (`09_numeric_profile.sql`, `10_date_profile.sql`): count, minimum,
  maximum, 1st/50th/99th percentiles, share of zeros and negatives. Extremes use every row;
  percentiles use a fixed 10% of cases (`case_id % 10 = 0`).
- **Candidates** were found from the profiles: extremes far beyond the 99th percentile, dates far
  from the bulk of their column, single values holding a large share, negative values.
- **Columns were grouped by meaning**, and one check was run per group:
  - birth dates: found by searching descriptions for *birth* and the whole word *age*
    (`11a_birth_columns.sql`); ages checked at the decision date (`11b_age_check.sql`).
    No column describes an age directly.
  - interest rates: found by searching for the whole word *rate* or *interest*
    (`15a_rate_columns.sql`); range and negative values checked (`15b_rate_check.sql`).
  - date precision: share of dates per day of the month (`14_day_of_month.sql`).
- **Each candidate was confirmed** with an exact count (`12_top_values.sql`, `13_date_counts.sql`,
  `16_suspect_checks.sql`).

## General rules 

- Confirmed placeholder values → NULL.
- Impossible values → NULL (or the record dropped, for dates after the decision).
- Censored values (a date standing for "on or before") → kept, with a flag.
- Extreme but real values → kept. Tree models only use the order of values; for the logistic
  regression benchmark they are capped at the 1st/99th percentile of the training window.
- Rare categories (below 0.5% of rows) → merged into "other"; unseen categories → "unknown".

## Issues and decisions

### Placeholder values

| Column(s) | Issue | Evidence | Decision |
|---|---|---|---|
| 53 masked (M) columns | Code `a55475b1` used as "missing" | Most common value in 53 of 63 M columns, across unrelated tables; median ~73% of rows | → NULL |
| `dateofcredend_353d`, `dateofrealrepmt_138d` (credit_bureau_a_1), `dateofbirth_337d` (static_cb_0) | Dates in 1900 (1900-01-01, 1900-01-15) | 104 / 31 / 3 rows | → NULL |
| `dateofcredend_353d`, `dateofcredend_289d`, `dateofrealrepmt_138d` (credit_bureau_a_1) | Date 2098-01-15 | 801 / 6 / 8 rows | → NULL |
| `dpdmaxdateyear_742t`, `overdueamountmaxdateyear_432t` (credit_bureau_b_1) | Year 1900 | 1 row each | → NULL |
| `dtlastpmtallstes_4499206d` (static_0) | One day, 2019-09-16, holds 2.4% of values, 6× the next date: possible system date (a load or update date written in where the real date was unknown) | `12_top_values.sql` | NULL (system date; the column is 23% post-decision, see Timing) |
| Employer names in all three tax registries (`name_4527232m`, `name_4917606m`, `employername_160m`) | Code `5e180ef0` in 6–8% of rows, 12× the next most common value; appears in no other column | `12_top_values.sql`, `08_value_share.sql` | Possible placeholder, unconfirmed: keep, add a flag |

### Censored dates

| Column(s) | Issue | Evidence | Decision |
|---|---|---|---|
| `datefirstoffer_1144d` (static_0) | Two legacy dates (2007-10-29, 2008-04-03) hold 36% of values; only 120 rows in all of 2009: offers before a system migration stamped with these dates | 252,080 of 692,924 | Keep; flag "legacy date"; "days since" set to NULL for flagged rows |
| `firstclxcampaign_1125d` (static_0) | The earliest date, 2016-01-31, holds 34% of values, 8× the next date: recording starts there | 229,032 of 667,445 | Keep; flag "on or before 2016-01-31"; "days since" set to NULL for flagged rows |

Without the flag, "days since" features would mix censored and real values, and drift by
themselves: the censored value grows by one every day as the decision date moves on.

### Date precision

| Column(s) | Issue | Evidence | Decision |
|---|---|---|---|
| `empl_employedfrom_271d` (person_1) | Recorded to the month (86.5% of dates on the 15th); start dates pile up in January (start year known, month not) | `14_day_of_month.sql`, `13_date_counts.sql`: top months are all January | Keep; use employment length in whole years |

### Impossible values

| Column(s) | Issue | Evidence | Decision |
|---|---|---|---|
| `dateofbirth_337d`, `dateofbirth_342d` (static_cb_0) | Applicant age under 18 or over 100 at the decision | 48 under 18, 26 over 100 (`11b_age_check.sql`) | → NULL |
| `dpdmax_757p` (credit_bureau_a_1), `pmts_dpd_303p` (credit_bureau_a_2) | Negative days past due (down to −30) | 1,030 rows in `dpdmax_757p` (0.02%) | → NULL |
| `interesteffectiverate_369l` (credit_bureau_b_1) | Negative interest rate | 1 value (−1.1) | → NULL |
| `amount_416a` (deposit_1) | Negative deposit amount | A few rows (0.01%) | → NULL |

### Interest rates

| Column(s) | Issue | Evidence | Decision |
|---|---|---|---|
| Bureau rate columns: `annualeffectiverate_199l`, `annualeffectiverate_63l`, `interestrate_508l`, `nominalrate_281l`, `nominalrate_498l` (credit_bureau_a_1); `interesteffectiverate_369l`, `interestrateyearly_538l` (credit_bureau_b_1) | Many values far above 100%: yearly rates of short-term loans (common values are multiples of 365, e.g. 182.5, 730: daily rate × 365). The very top may include unit errors, which can't be identified | e.g. `annualeffectiverate_199l`: p99 48,545; 114,326 values above 100. `nominalrate_498l`: p99 730; 113,407 above 100 | Keep; no upper limit (very expensive credit is likely a strong risk signal); cap at 1st/99th percentile of the training window for logistic regression |
| `eir_270l`, `interestrate_311l` (static_0) | Rates stored as fractions (0.40 = 40%), unlike the bureau tables (percentages). The two columns look identical | Same count (1,335,826), median (0.4005), p99 and max (0.45) | Keep; convert to % if compared with bureau rates |
| `interestrategrace_34l` (static_0) | Constant: 0 in every non-empty row | 20,883 values, all 0 | Only "filled or not" carries information |

### Extreme values

| Column(s) | Issue | Evidence | Decision |
|---|---|---|---|
| Money amounts in credit_bureau_a_1, credit_bureau_a_2, credit_bureau_b_1 (e.g. `credlmt_935a`, overdue amounts, `collater_valueofguarantee_*`) | Isolated extremes, up to 70,000× the 99th percentile; the same few contracts repeat across related columns | e.g. 437,339,700 in five overdue-amount columns | Keep; cap at 1st/99th percentile for logistic regression |

### Tax registries

| Column(s) | Issue | Evidence | Decision |
|---|---|---|---|
| `amount_4527230a` (a), `amount_4917619a` (b), `pmtamount_36a` (c) | Registry `b` on a ~10× larger scale than `a` and `c`. Since `b` only covers the period from the COVID break, stacking the three as they are would create an artificial jump at the break | Medians 1,400 (a), 13,042 (b), 1,353 (c); p99 16,052 / 126,890 / 15,883 | Rescale per registry before combining the three into one tax-registry table |

## Checked and kept

- **"Days before due" columns** (`*dbd*`, static_0): negative values mean paid early (descriptions:
  "days past due or days before due"). Up to 95% negative.
- **Balance and turnover columns** (`credacc_*` in applprev_1, `*outstandbalance*` in static_0,
  debit-card turnover and balance): negative values are plausible (overpayment, refunds); the sign
  convention is not documented. Up to 23% negative (`credacc_minhisbal_90a`). One client at
  −7.6 million in two outstanding-balance columns: revisit if these columns matter in the model.
- **`riskassesment_940t`** (static_cb_0): a score; negative values are normal.
- **`refreshdate_3813885d`** (credit_bureau_a_1): clusters on batch refresh dates, as expected for
  a refresh process.
- **`credor_3940957m`** (credit_bureau_b_1): `b619fa46` holds 36%, the next creditor 22%: a dominant
  creditor, not a placeholder.
- **Birth dates**: `birthdate_574d` (static_cb_0) and `birth_259d` (person_1, applicant row): ages
  21–76, no impossible values. `birthdate_87d` (person_1): about 1% filled; children's ages on
  relatives' rows are valid.
- **`contractmaturitydate_151d`** (credit_bureau_b_1): dates up to 2045 are planned end dates.

## Timing and leakage

Queries: `sql/eda/17`–`21`. Development weeks (0–78) only; the holdout is not used.

### Key fact: each case was captured mostly up to ~14 days after its decision
- The tax authority's response arrives 3–14 days after the decision:
  `responsedate_*`, `assignmentdate_4527235d` (static_cb_0), `recorddate_4527225d`
  (tax_registry_a_1: one date per case, the date of the answer, not of the deductions).
- Credit-bureau updates and "last event" dates show the same lag (median 5–14 days after).
- The share of dates after the decision is roughly the same in early weeks and in the holdout:
  a fixed lag after each decision, not an end-of-period extraction.

So every event in the ~14 days after a decision is information the lender did not have.

### Kinds of date and their treatment

| Kind | Columns | Evidence | Decision |
|---|---|---|---|
| Retrieval dates (when data was obtained) | `responsedate_*`, `assignmentdate_*`, `recorddate_4527225d`, `refreshdate_3813885d`, `lastupdate_*` | ~100% after (tax), 51–89% after (bureau updates) | Never used as features; records kept |
| Planned dates (future by design) | `dateofcredend_289d`, `contractmaturitydate_151d`, `dateofcredend_353d` (planned end of closed contracts; actual closure is `dateofrealrepmt_138d`), `firstdatedue_489d`, `firstnonzeroinstldate_307d`, `contractenddate_991d` | 97–99% after for active contracts | Keep, as "days until" |
| Event dates in depth-1/2 tables | e.g. `creationdate_885d`, `approvaldate_319d`, `dateofcredstart_739d`, `dateofrealrepmt_138d`, `numberofoverdueinstlmaxdat_641d`, `overdueamountmax2date_1142d`, `contractdate_551d`, `pmts_date_1107d`, tax deduction/processing dates | 0.5–22% after | Records dated after the decision dropped before aggregating ("on or before" kept) |
| Event dates in `static_0` | e.g. `lastdelinqdate_224d`, `datelastunpaid_3546854d`, `lastrejectdate_50d`, `lastapplicationdate_877d`, `dtlastpmtallstes_4499206d`, `firstclxcampaign_1125d` | 1–23% after | After the decision → NULL |
| Mostly post-decision | `lastrepayingdate_696d`, `validfrom_1069d` | (83% after, 2,377 values), (36% after; no values in the holdout) | Drop the column |

### Evidence that post-decision events carry the outcome

Default rate of cases with a date after the decision vs cases with all dates before (`19_events_after_decision.sql`):

| Column(s) | Ratio |
|---|---|
| New contracts: `dateofcredstart_739d`, `contractdate_551d` | 2.1 |
| Overdue events on active contracts: `numberofoverdueinstlmaxdat_641d`, `overdueamountmax2date_1142d` | 2.1 |
| `firstclxcampaign_1125d` | 2.0 |
| Rejections, unpaid instalments, delinquencies: `lastrejectdate_50d`, `datelastunpaid_3546854d`, `lastdelinqdate_224d`, `maxdpdinstldate_3546855d` | 1.6–1.8 |
| New and approved applications: `creationdate_885d`, `approvaldate_319d`, `lastactivateddate_801d` | 1.5 |
| Payments and tax deductions: `dtlastpmtallstes_*`, `dtlastpmt_581d`, `pmts_date_1107d`, tax dates | 0.9–1.1 |

Late payments, rejections, new credit and new applications in the two weeks after a decision mean
a client is up to twice as likely to default. Payments and tax deductions make no difference; they
are removed too, by the same rule (consistent, and costs nothing).

### Pre-computed columns in `static_0`
- Some `static_0` columns summarise a depth-1 table before any timing filter: `lastapplicationdate_877d`
  = latest `creationdate_885d` (applprev_1), `lastapprdate_640d` = latest `approvaldate_319d`
  (identical counts after the decision: 101,607 and 30,433).
  Need to rebuild from cleaned depth-1 records; the provider's versions are dropped.
- Other pre-computed counts cannot be cleaned record by record. Their standalone Gini is in the
  normal range (see below). → Kept; residual risk recorded.

### Standalone Gini (`18a`–`18c`)
- Median |Gini| 0.07, 99th percentile 0.35, maximum 0.42 (`riskassesment_940t`): no column is
  "too good to be true".
- The strongest columns are payment-behaviour history (days past due, share of instalments paid late,
  overdue amounts), as expected.
- No column is much stronger in early weeks than in later weeks (largest difference < 0.5).
- `riskassesment_940t`: strongest single column, stable over time (0.41 / 0.43), 3.5% coverage;
  assumed obtained at application → kept.


### Values possibly measured at capture ("now") rather than at the decision

Test: a leaking column would be far more predictive than comparable history
columns, or much more predictive in early weeks than in late weeks.

| Column | Why suspected | Gini (all / weeks 0–38 / 39–78) | Comparable columns | Decision |
|---|---|---|---|---|
| `avgdpdtolclosure24_3658938p` (static_0) | For ongoing contracts, "calculation is based on the current date" | 0.33 / 0.33 / 0.32 | Other 12–24-month payment-delay columns: 0.33–0.36 | Keep; residual risk: window may include up to ~14 days after the decision |
| `riskassesment_940t` (static_cb_0) | Creditworthiness estimate | −0.42 / −0.41 / −0.43 | Strongest column, but stable over time; 3.5% coverage | Keep (assumed a bureau score obtained at application) |
| `credacc_actualbalance_314a` (applprev_1) | "Actual" balance | −0.19 / −0.17 / −0.18 | Within the normal range; stable | Keep |
| `debtoverdue_47a` (credit_bureau_a_1) | Current overdue debt | 0.08 / 0.09 / 0.08 | Weaker than historical overdue maxima (~0.29) | Keep |
| `currdebt_22a` (static_0) | Current debt | 0.05 / 0.02 / 0.07 | Weak; stronger after COVID (drift, not leakage) | Keep |
| `fortoday_1092l` (static_cb_0) | "Credit history for today" | 0.02 / 0.03 / 0.02 | Weak; 2.3% coverage | Keep |
| `actualdpd_943p` (applprev_1) | "Actual" days past due | 0.01 / 0.01 / 0.01 | Near zero | Keep |

None of the suspects is more predictive than comparable history columns, and none is much
stronger in early weeks: no evidence that "current" values describe the situation long after the
decision, consistent with the ~14-day capture lag.

### Logical order and consistency (`20`, `21`)

| Column(s) | Issue | Evidence | Decision |
|---|---|---|---|
| `dateofcredstart_739d`, `dateofcredstart_181d` (credit_bureau_a_1) | Descriptions wrong: 739d is the start of **active** contracts, 181d of **closed** contracts | Always filled together with the active / closed end dates; 0 / 0.004% start-after-end violations with this reading | Use the corrected meanings; fix labels |
| credit_bureau_a_1 layout | A row holds an active and a closed contract side by side (68.9% of rows with an active contract also hold a closed one) | Layout query | Aggregate active and closed columns as two separate sets |
| `numberofoverdueinstlmax_1039l` (credit_bureau_a_1) | Description copied from `numberofoutstandinstls_59l` (equal in only 0.9% of rows); the name means maximum number of overdue instalments | Comparison with 59l and 320l | Use the name's meaning; fix the label |
| Contract, application and deposit date pairs | Start after end / closure / overdue date, creation after approval, approval after activation, employment after application or before age 14, deposit end before opening | 291 / 4,609 / 440 / 573 / 20 / 18 / 1,848 / 208 / 56 / 16 / 7 rows | Both dates of the pair → NULL |
| Instalment pairs (credit_bureau_a_1) | Outstanding instalments above instalments | 1 / 417 rows | Both counts → NULL |
| `dateactivated_425d` vs `firstnonzeroinstldate_307d` (applprev_1) | First instalment before activation in 2.9% of pairs: too common for errors | 89,571 rows | Keep both; no feature from their difference |
| `numberofoverdueinstlmaxdat_148d` vs `dateofrealrepmt_138d` (closed contracts) | Worst overdue date after closure in 6.2% of pairs (post-closure collection?) | 124,812 rows | Keep; no feature from the difference |
| `dateofbirth_337d`, `birthdate_574d` (static_cb_0) | Same birth date as `birth_259d` (person_1) in 99.85% / ~100% of cases | 2,067 / 5 differences | Use `birth_259d`; the others are duplicates |
| `static_0` instalment counts | Counts that should be subsets contradict each other in up to 83% of rows, even within the same column family | Order checks | Different, undocumented windows or contract sets: no rules, NULLs or ratios between them |
| Applicant employment (`empl_employedfrom_271d`), `pmtnum_8l` vs `tenor_203l`, active contract dates, `contractdate_551d` vs maturity | Checked | 0 violations | Clean |
