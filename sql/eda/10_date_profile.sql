-- For ONE date column ({column} of {table}): count, extremes and percentiles.
-- Same approach as 09_numeric_profile.sql: extremes from every row, percentiles from a
-- fixed 10% of cases.

WITH summary AS (
    SELECT COUNT({column})                                        AS n_values,
           MIN({column})                                          AS min_date,
           MAX({column})                                          AS max_date,
           percentile_disc(ARRAY[0.01, 0.5, 0.99])
               WITHIN GROUP (ORDER BY {column})
               FILTER (WHERE case_id % 10 = 0)                    AS percentiles
    FROM {table}
)
SELECT n_values,
       min_date,
       percentiles[1]  AS p01,
       percentiles[2]  AS p50,
       percentiles[3]  AS p99,
       max_date
FROM summary;