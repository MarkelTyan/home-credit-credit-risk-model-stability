-- credit_bureau_b: share of each date after the decision, and its precision (share on the 1st and 15th).
-- Development weeks only.
SELECT 'b_1 contractdate_551d'                                                             AS date_column,
       COUNT(t.contractdate_551d)                                                          AS n_filled,
       ROUND(100.0 * COUNT(*) FILTER (WHERE t.contractdate_551d > b.date_decision)
             / NULLIF(COUNT(t.contractdate_551d), 0), 2)::double precision                 AS pct_after,
       ROUND(100.0 * COUNT(*) FILTER (WHERE EXTRACT(DAY FROM t.contractdate_551d) = 1)
             / NULLIF(COUNT(t.contractdate_551d), 0), 1)::double precision                 AS pct_day_1,
       ROUND(100.0 * COUNT(*) FILTER (WHERE EXTRACT(DAY FROM t.contractdate_551d) = 15)
             / NULLIF(COUNT(t.contractdate_551d), 0), 1)::double precision                 AS pct_day_15
FROM raw.credit_bureau_b_1 AS t JOIN raw.base AS b USING (case_id)
WHERE b.week_num < :first_holdout_week
UNION ALL
SELECT 'b_1 contractmaturitydate_151d',
       COUNT(t.contractmaturitydate_151d),
       ROUND(100.0 * COUNT(*) FILTER (WHERE t.contractmaturitydate_151d > b.date_decision)
             / NULLIF(COUNT(t.contractmaturitydate_151d), 0), 2)::double precision,
       ROUND(100.0 * COUNT(*) FILTER (WHERE EXTRACT(DAY FROM t.contractmaturitydate_151d) = 1)
             / NULLIF(COUNT(t.contractmaturitydate_151d), 0), 1)::double precision,
       ROUND(100.0 * COUNT(*) FILTER (WHERE EXTRACT(DAY FROM t.contractmaturitydate_151d) = 15)
             / NULLIF(COUNT(t.contractmaturitydate_151d), 0), 1)::double precision
FROM raw.credit_bureau_b_1 AS t JOIN raw.base AS b USING (case_id)
WHERE b.week_num < :first_holdout_week
UNION ALL
SELECT 'b_2 pmts_date_1107d',
       COUNT(t.pmts_date_1107d),
       ROUND(100.0 * COUNT(*) FILTER (WHERE t.pmts_date_1107d > b.date_decision)
             / NULLIF(COUNT(t.pmts_date_1107d), 0), 2)::double precision,
       ROUND(100.0 * COUNT(*) FILTER (WHERE EXTRACT(DAY FROM t.pmts_date_1107d) = 1)
             / NULLIF(COUNT(t.pmts_date_1107d), 0), 1)::double precision,
       ROUND(100.0 * COUNT(*) FILTER (WHERE EXTRACT(DAY FROM t.pmts_date_1107d) = 15)
             / NULLIF(COUNT(t.pmts_date_1107d), 0), 1)::double precision
FROM raw.credit_bureau_b_2 AS t JOIN raw.base AS b USING (case_id)
WHERE b.week_num < :first_holdout_week;