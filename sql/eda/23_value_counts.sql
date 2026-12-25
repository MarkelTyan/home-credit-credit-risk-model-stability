-- Every value of ONE column ({column} of {table}) with its share of non-missing rows
-- (at most 40 values). Used to define category-based features.

SELECT {column}::text                                                       AS value,
       COUNT(*)                                                             AS n_rows,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)::double precision AS pct
FROM {table}
WHERE {column} IS NOT NULL
GROUP BY {column}
ORDER BY n_rows DESC
LIMIT 40;