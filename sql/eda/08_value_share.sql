-- Share of rows holding one given value (:value), in every column of the raw tables
-- where that value is among the column's most common values.
-- Use it to measure a suspected placeholder code (e.g. a "missing" marker) found in
-- the column profile (07_column_profile.sql).
--
-- Reads pg_stats (sampled statistics, up to 100 most common values per column):
-- a frequent value is always found; a rare one (well under 1% of rows) may be missed.
-- For an exact count of a specific value, scan the column instead.

WITH stats AS (
    SELECT tablename::text                AS table_name,
           attname::text                  AS column_name,
           most_common_freqs              AS common_freqs,
           array_position(most_common_vals::text::text[], CAST(:value AS text)) AS value_position
    FROM pg_stats
    WHERE schemaname = 'raw'
      AND tablename NOT IN ('base', 'feature_definitions')
)
SELECT table_name,
       column_name,
       value_position                                                      AS frequency_rank,
       ROUND((100 * common_freqs[value_position])::numeric, 1)::double precision AS value_pct
FROM stats
WHERE value_position IS NOT NULL
ORDER BY value_pct DESC;
       