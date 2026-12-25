-- Registries a and b in the weeks where both were active with many cases (62-65): amount percentiles.
-- The same ratio at every percentile = one constant scale factor.
SELECT 'a' AS registry, COUNT(*) AS rows,
       percentile_cont(ARRAY[0.1, 0.25, 0.5, 0.75, 0.9]) WITHIN GROUP (ORDER BY t.amount_4527230a) AS pcts
FROM raw.tax_registry_a_1 AS t JOIN raw.base AS b USING (case_id)
WHERE b.week_num BETWEEN 62 AND 65
UNION ALL
SELECT 'b', COUNT(*),
       percentile_cont(ARRAY[0.1, 0.25, 0.5, 0.75, 0.9]) WITHIN GROUP (ORDER BY t.amount_4917619a)
FROM raw.tax_registry_b_1 AS t JOIN raw.base AS b USING (case_id)
WHERE b.week_num BETWEEN 62 AND 65;