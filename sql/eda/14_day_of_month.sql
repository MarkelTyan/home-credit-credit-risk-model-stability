-- Share of non-missing dates on each day of the month (1-31) for ONE date column.
-- A column where one day holds most rows (e.g. the 15th) is recorded to the month,
-- not the day: the day itself carries no information.

SELECT EXTRACT(DAY FROM {column})::int                                 AS day_of_month,
       COUNT(*)                                                        AS n_rows,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)::double precision AS pct
FROM {table}
WHERE {column} IS NOT NULL
GROUP BY 1
ORDER BY 1;