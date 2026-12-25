-- Tax registries b and c: share of deduction dates after the decision, precision (1st / 15th of the month),
-- and rows per case. Development weeks only. Registry a has no date per row (only the answer date).
SELECT 'b deductiondate_4917603d'                                                           AS date_column,
       COUNT(t.deductiondate_4917603d)                                                      AS n_filled,
       ROUND(100.0 * COUNT(*) FILTER (WHERE t.deductiondate_4917603d > b.date_decision)
             / NULLIF(COUNT(t.deductiondate_4917603d), 0), 2)::double precision             AS pct_after,
       ROUND(100.0 * COUNT(*) FILTER (WHERE EXTRACT(DAY FROM t.deductiondate_4917603d) = 1)
             / NULLIF(COUNT(t.deductiondate_4917603d), 0), 1)::double precision             AS pct_day_1,
       ROUND(100.0 * COUNT(*) FILTER (WHERE EXTRACT(DAY FROM t.deductiondate_4917603d) = 15)
             / NULLIF(COUNT(t.deductiondate_4917603d), 0), 1)::double precision             AS pct_day_15,
       ROUND(COUNT(*)::numeric / COUNT(DISTINCT t.case_id), 1)::double precision            AS rows_per_case
FROM raw.tax_registry_b_1 AS t JOIN raw.base AS b USING (case_id)
WHERE b.week_num < :first_holdout_week
UNION ALL
SELECT 'c processingdate_168d',
       COUNT(t.processingdate_168d),
       ROUND(100.0 * COUNT(*) FILTER (WHERE t.processingdate_168d > b.date_decision)
             / NULLIF(COUNT(t.processingdate_168d), 0), 2)::double precision,
       ROUND(100.0 * COUNT(*) FILTER (WHERE EXTRACT(DAY FROM t.processingdate_168d) = 1)
             / NULLIF(COUNT(t.processingdate_168d), 0), 1)::double precision,
       ROUND(100.0 * COUNT(*) FILTER (WHERE EXTRACT(DAY FROM t.processingdate_168d) = 15)
             / NULLIF(COUNT(t.processingdate_168d), 0), 1)::double precision,
       ROUND(COUNT(*)::numeric / COUNT(DISTINCT t.case_id), 1)::double precision
FROM raw.tax_registry_c_1 AS t JOIN raw.base AS b USING (case_id)
WHERE b.week_num < :first_holdout_week
UNION ALL
SELECT 'a (no row date)', COUNT(*), NULL, NULL, NULL,
       ROUND(COUNT(*)::numeric / COUNT(DISTINCT t.case_id), 1)::double precision
FROM raw.tax_registry_a_1 AS t JOIN raw.base AS b USING (case_id)
WHERE b.week_num < :first_holdout_week;