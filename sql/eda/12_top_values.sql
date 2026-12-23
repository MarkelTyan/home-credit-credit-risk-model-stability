-- The 5 most common values of ONE column ({column} of {table}), with their exact share
-- of non-missing rows. Used to check a suspected placeholder against the next most
-- common values: a placeholder usually stands far above every real value.

SELECT {column}::text                                               AS value,
       COUNT(*)                                                     AS n_rows,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)::double precision AS pct
FROM {table}
WHERE {column} IS NOT NULL
GROUP BY {column}
ORDER BY n_rows DESC
LIMIT 5;