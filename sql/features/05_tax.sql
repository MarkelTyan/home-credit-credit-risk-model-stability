-- Tax registries (tax_registry_a_1, _b_1, _c_1): one source, three providers over time, combined into
-- one list of deductions per case. One row per case.
-- Providers: c (weeks 0-40), a (34-65, fading out after), b (from 62). One provider per case:
-- a duplicates c for 82,920 cases (same count, min and max in 97-100% of them) and shares 4,246 cases
-- with b, so a is used only for cases with neither c nor b (sql/eda/30_tax_overlap.sql).
-- The check uses the raw tables: whether a provider delivered data must not depend on timing filters.
-- Registry b amounts divided by 8.2: the b / a ratio is 8.1-8.4 at every percentile in the weeks both
-- were active (62-65, sql/eda/31_tax_scale.sql). A fixed constant decided on development weeks.
-- Deductions dated after the decision are already dropped for b and c (cleaning views).
-- Registry a has no row dates: residual risk.
-- No provider column and no date-based features: both would mark the period (a has no row dates),
-- standing in for calendar time.
-- Employer code 5e180ef0 (6-8% in every provider): "employer unknown".
-- No semicolons inside comments: build_features splits this file on them.

DROP TABLE IF EXISTS features.agg_tax;

CREATE TABLE features.agg_tax AS
WITH deductions AS (
    SELECT case_id, pmtamount_36a AS amount, employername_160m AS employer
    FROM features.clean_tax_registry_c_1
    UNION ALL
    SELECT case_id, amount_4917619a / 8.2, name_4917606m
    FROM features.clean_tax_registry_b_1
    UNION ALL
    SELECT t.case_id, t.amount_4527230a, t.name_4527232m
    FROM features.clean_tax_registry_a_1 AS t
    WHERE NOT EXISTS (SELECT 1 FROM raw.tax_registry_c_1 AS c WHERE c.case_id = t.case_id)
      AND NOT EXISTS (SELECT 1 FROM raw.tax_registry_b_1 AS b WHERE b.case_id = t.case_id)
)
SELECT case_id,
       COUNT(amount)                                                  AS tx_n_deductions,
       AVG(amount)                                                    AS tx_amount_mean,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY amount)            AS tx_amount_median,
       MIN(amount)                                                    AS tx_amount_min,
       MAX(amount)                                                    AS tx_amount_max,
       SUM(amount)                                                    AS tx_amount_sum,
       stddev_pop(amount) / NULLIF(AVG(amount), 0)                    AS tx_amount_cv,
       COUNT(DISTINCT employer) FILTER (WHERE employer <> '5e180ef0') AS tx_n_employers,
       AVG((employer = '5e180ef0')::int)                              AS tx_share_employer_unknown,
       CASE WHEN COUNT(amount) > 0 THEN 1 ELSE 0 END::smallint        AS has_tax
FROM (SELECT case_id FROM raw.base) AS b
LEFT JOIN deductions USING (case_id)
GROUP BY case_id;

ALTER TABLE features.agg_tax ADD PRIMARY KEY (case_id);