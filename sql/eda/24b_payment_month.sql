-- credit_bureau_a_2, active-contract payment rows: where does the payment month fall relative to the
-- decision's month, and how often is the DPD of that month zero? 10% sample of cases.
WITH p AS (
    SELECT CASE WHEN c.pmts_year_1139t BETWEEN 1901 AND 2100 AND c.pmts_month_158t BETWEEN 1 AND 12
                THEN make_date(c.pmts_year_1139t::int, c.pmts_month_158t::int, 1) END AS pay_month,
           c.pmts_dpd_1073p,
           date_trunc('month', b.date_decision)::date AS decision_month
    FROM raw.credit_bureau_a_2 AS c
    JOIN raw.base AS b USING (case_id)
    WHERE c.case_id % 10 = 0
      AND c.pmts_year_1139t IS NOT NULL
)
SELECT CASE WHEN pay_month < decision_month THEN '1 before the decision month'
            WHEN pay_month = decision_month THEN '2 the decision month'
            ELSE                                 '3 later month' END                AS pay_month_is,
       COUNT(*)                                                                 AS n,
       COUNT(pmts_dpd_1073p)                                                    AS n_with_dpd,
       ROUND(100.0 * AVG((pmts_dpd_1073p = 0)::int), 1)::double precision       AS pct_zero_dpd
FROM p
GROUP BY 1
ORDER BY 1;