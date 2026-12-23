-- How the dates of ONE date column ({column} of {table}) relate to the decision date.
--   after_pct:      share of dates after the decision (information from after the decision?)
--   same_day_pct:   share on the decision day itself
--   days after:     how far after, for the dates that are after
--   early vs late:  share after the decision in weeks 0-38 and in the holdout weeks 79-91.
--                   A much higher share in early weeks would mean data was extracted at the
--                   end of the period; a flat share means a fixed lag after each decision.

WITH d AS (
    SELECT t.{column} - b.date_decision AS days_after,      -- date minus date = days
           b.week_num
    FROM {table} AS t
    JOIN raw.base AS b USING (case_id)
    WHERE t.{column} IS NOT NULL
)
SELECT COUNT(*)                                                              AS n_values,
       ROUND(100.0 * AVG((days_after > 0)::int), 2)::double precision        AS after_pct,
       ROUND(100.0 * AVG((days_after = 0)::int), 2)::double precision        AS same_day_pct,
       percentile_disc(0.5)  WITHIN GROUP (ORDER BY days_after)
           FILTER (WHERE days_after > 0)                                     AS p50_days_after,
       percentile_disc(0.99) WITHIN GROUP (ORDER BY days_after)
           FILTER (WHERE days_after > 0)                                     AS p99_days_after,
       MAX(days_after)                                                       AS max_days_after,
       ROUND(100.0 * AVG((days_after > 0)::int)
           FILTER (WHERE week_num <= 38), 2)::double precision               AS after_pct_weeks_0_38,
       ROUND(100.0 * AVG((days_after > 0)::int)
           FILTER (WHERE week_num >= 79), 2)::double precision               AS after_pct_weeks_79_91
FROM d;