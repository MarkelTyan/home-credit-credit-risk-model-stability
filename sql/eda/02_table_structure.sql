-- For ONE raw table: rows, distinct cases, coverage of base cases, and the
-- distribution of rows per case. {table} is replaced by the table's name.

WITH per_case AS (
    SELECT case_id, COUNT(*) AS n_rows
    FROM {table}
    GROUP BY case_id
)
SELECT SUM(n_rows)::bigint                                                   AS n_rows, --PostgreSQL returns a sum of counts as an exact decimal, so ::bigint converts it back to a whole number for pandas.
       COUNT(*)                                                              AS n_cases,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM raw.base), 1)::double precision
                                                                             AS coverage_pct,   --converts to an ordinary float so pandas gets numbers, not Decimal objects.
       ROUND(AVG(n_rows), 1)::double precision                               AS mean_rows_per_case,
       percentile_cont(0.5)  WITHIN GROUP (ORDER BY n_rows)                  AS median_rows_per_case,
       percentile_cont(0.99) WITHIN GROUP (ORDER BY n_rows)                  AS p99_rows_per_case,
       MAX(n_rows)                                                           AS max_rows_per_case
FROM per_case;

