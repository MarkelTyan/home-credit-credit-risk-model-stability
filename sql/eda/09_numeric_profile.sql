-- For ONE numeric column ({column} of {table}): count, extremes, zeros, negatives and
-- percentiles.
--   * Count, min, max, zeros and negatives use every row (cheap, and rare placeholder
--     values show up at the extremes).
--   * Percentiles use a fixed 10% of cases (case_id % 10 = 0): sorting is expensive on
--     the large tables, and the same cases are used in every table.

WITH summary AS (
    SELECT COUNT({column})                                        AS n_values,
           MIN({column})                                          AS min_value,
           MAX({column})                                          AS max_value,
           COUNT(*) FILTER (WHERE {column} = 0)                   AS n_zero,
           COUNT(*) FILTER (WHERE {column} < 0)                   AS n_negative,
           percentile_disc(ARRAY[0.01, 0.5, 0.99])
               WITHIN GROUP (ORDER BY {column})
               FILTER (WHERE case_id % 10 = 0)                    AS percentiles
    FROM {table}
)
SELECT n_values,
       min_value::double precision                                        AS min_value,
       percentiles[1]::double precision                                   AS p01,
       percentiles[2]::double precision                                   AS p50,
       percentiles[3]::double precision                                   AS p99,
       max_value::double precision                                        AS max_value,
       ROUND(100.0 * n_zero     / NULLIF(n_values, 0), 2)::double precision AS zero_pct,
       ROUND(100.0 * n_negative / NULLIF(n_values, 0), 2)::double precision AS negative_pct
FROM summary;