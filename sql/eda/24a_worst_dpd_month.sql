-- credit_bureau_a_1, active contracts started on or before the decision: where does the month of the
-- worst DPD fall relative to the decision's month, and how often is the worst DPD zero?
-- 10% sample of cases.
WITH a AS (
    SELECT CASE WHEN t.dpdmaxdateyear_596t BETWEEN 1901 AND 2100 AND t.dpdmaxdatemonth_89t BETWEEN 1 AND 12
                THEN make_date(t.dpdmaxdateyear_596t::int, t.dpdmaxdatemonth_89t::int, 1) END AS worst_month,
           t.dpdmax_139p,
           date_trunc('month', b.date_decision)::date AS decision_month
    FROM raw.credit_bureau_a_1 AS t
    JOIN raw.base AS b USING (case_id)
    WHERE t.case_id % 10 = 0
      AND t.dpdmax_139p IS NOT NULL
      AND t.dateofcredstart_739d <= b.date_decision
)
SELECT CASE WHEN worst_month IS NULL            THEN '1 no month'
            WHEN worst_month < decision_month  THEN '2 before the decision month'
            WHEN worst_month = decision_month  THEN '3 the decision month'
            ELSE                                    '4 later month' END            AS worst_month_is,
       COUNT(*)                                                                 AS n,
       ROUND(100.0 * AVG((dpdmax_139p = 0)::int), 1)::double precision          AS pct_zero_dpd
FROM a
GROUP BY 1
ORDER BY 1;