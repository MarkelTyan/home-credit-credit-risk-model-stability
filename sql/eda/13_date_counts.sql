-- Number of rows per period for ONE date column. :unit is 'year' or 'month'.
-- Shows gaps (e.g. a year with almost no rows) and heaping (e.g. every January).

SELECT date_trunc(CAST(:unit AS text), {column})::date                 AS period,
       COUNT(*)                                                        AS n_rows,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)::double precision AS pct
FROM {table}
WHERE {column} IS NOT NULL
GROUP BY 1
ORDER BY 1;