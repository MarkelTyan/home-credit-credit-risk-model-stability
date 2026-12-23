-- are the keys clean?

--   n_duplicate_keys: key combinations ({keys}) that appear more than once
--   n_orphan_rows:    rows whose case_id does not exist in raw.base

SELECT
    (SELECT COUNT(*)
     FROM (SELECT {keys}
           FROM {table}
           GROUP BY {keys}
           HAVING COUNT(*) > 1) AS duplicates)                AS n_duplicate_keys,

    (SELECT COUNT(*)
     FROM {table} AS t
     WHERE NOT EXISTS (SELECT 1 FROM raw.base AS b
                       WHERE b.case_id = t.case_id))          AS n_orphan_rows;