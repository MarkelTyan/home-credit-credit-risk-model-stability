-- Links between a depth-2 table ({table}) and its depth-1 parent ({parent}).
--   n_missing_parents: depth-1 records referred to by {table} that don't exist (should be 0)
--   pct_parents_with_children: share of {parent} records that have depth-2 rows

WITH child_keys AS (
    SELECT DISTINCT case_id, num_group1 FROM {table}
),
parent_keys AS (
    SELECT case_id, num_group1 FROM {parent}
)
SELECT
    (SELECT COUNT(*) FROM child_keys)                                   AS n_child_parent_keys,

    (SELECT COUNT(*)
     FROM child_keys AS c
     WHERE NOT EXISTS (SELECT 1 FROM parent_keys AS p
                       WHERE p.case_id = c.case_id
                         AND p.num_group1 = c.num_group1))              AS n_missing_parents,

    ROUND(100.0 *
          (SELECT COUNT(*)
           FROM parent_keys AS p
           WHERE EXISTS (SELECT 1 FROM child_keys AS c
                         WHERE c.case_id = p.case_id
                           AND c.num_group1 = p.num_group1))
          / (SELECT COUNT(*) FROM parent_keys), 1)::double precision    AS pct_parents_with_children;