-- Leak test for ONE event-date column ({column} of {table}), development weeks 0-78:
-- default rate of cases with at least one date AFTER the decision, compared with cases
-- whose dates are all on or before it, and with cases without any date.
-- If post-decision information carries the outcome, "after" defaults much more often.

WITH per_case AS (
    SELECT t.case_id,
           bool_or(t.{column} > b.date_decision) AS any_after
    FROM {table} AS t
    JOIN raw.base AS b USING (case_id)
    WHERE t.{column} IS NOT NULL
    GROUP BY t.case_id
)
SELECT COUNT(*) FILTER (WHERE p.any_after)                                          AS cases_after,
       ROUND(100 * AVG(b.target) FILTER (WHERE p.any_after), 2)::double precision     AS default_pct_after,
       ROUND(100 * AVG(b.target) FILTER (WHERE NOT p.any_after), 2)::double precision AS default_pct_before,
       ROUND(100 * AVG(b.target) FILTER (WHERE p.case_id IS NULL), 2)::double precision AS default_pct_no_date
FROM raw.base AS b
LEFT JOIN per_case AS p USING (case_id)
WHERE b.week_num <= 78;