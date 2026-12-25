-- Tax registries: cases, rows and median deduction amount per registry and week (development weeks).
-- Shows when each provider was active, and whether amount scales differ in weeks where two overlap.
SELECT 'a' AS registry, b.week_num,
       COUNT(DISTINCT t.case_id)                                         AS cases,
       COUNT(*)                                                          AS rows,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY t.amount_4527230a)    AS median_amount
FROM raw.tax_registry_a_1 AS t JOIN raw.base AS b USING (case_id)
WHERE b.week_num < :first_holdout_week
GROUP BY b.week_num
UNION ALL
SELECT 'b', b.week_num, COUNT(DISTINCT t.case_id), COUNT(*),
       percentile_cont(0.5) WITHIN GROUP (ORDER BY t.amount_4917619a)
FROM raw.tax_registry_b_1 AS t JOIN raw.base AS b USING (case_id)
WHERE b.week_num < :first_holdout_week
GROUP BY b.week_num
UNION ALL
SELECT 'c', b.week_num, COUNT(DISTINCT t.case_id), COUNT(*),
       percentile_cont(0.5) WITHIN GROUP (ORDER BY t.pmtamount_36a)
FROM raw.tax_registry_c_1 AS t JOIN raw.base AS b USING (case_id)
WHERE b.week_num < :first_holdout_week
GROUP BY b.week_num
ORDER BY week_num, registry;