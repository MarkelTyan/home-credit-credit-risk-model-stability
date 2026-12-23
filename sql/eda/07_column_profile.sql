-- One row per data column of every raw table: type, description, missing values,
-- distinct values and most common value.
--
-- The statistics come from pg_stats, which ANALYZE fills from a random sample of
-- about 30,000 rows per table (ANALYZE ran at the end of each load in Phase 0).
-- They are estimates: fine for screening, not for exact counts.
-- If a table shows no statistics, run ANALYZE on it and query again.

SELECT c.table_name AS table_name,
       c.column_name AS column_name,
       fd.variable_original AS variable_original,
       c.data_type AS data_type,
       right(fd.variable_original, 1) AS suffix,
       fd.description AS description,
       ROUND((s.null_frac * 100)::numeric, 1)::double precision AS null_pct,
       ROUND(CASE WHEN s.n_distinct >= 0 THEN s.n_distinct
            ELSE -s.n_distinct * pc.reltuples END)::bigint AS n_distinct,
       (s.most_common_vals::text::text[])[1] AS most_common_value,
       ROUND((s.most_common_freqs[1] * 100)::numeric, 1)::double precision AS most_common_pct
FROM information_schema.columns AS c
LEFT JOIN pg_stats AS s
       ON s.schemaname = c.table_schema
      AND s.tablename = c.table_name
      AND s.attname = c.column_name
LEFT JOIN pg_class AS pc
       ON pc.relname = c.table_name
      AND pc.relnamespace = (SELECT oid FROM pg_namespace WHERE nspname = c.table_schema)
LEFT JOIN raw.feature_definitions AS fd
       ON fd.variable = c.column_name
WHERE c.table_schema = 'raw'
  AND c.table_name NOT IN ('base', 'feature_definitions')
    AND c.column_name NOT IN ('case_id', 'num_group1', 'num_group2')
ORDER BY c.table_name, c.ordinal_position;
