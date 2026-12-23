-- Which contracts does each start date belong to? For the rows where a start date is filled,
-- the share that also have an active-contract end date and a closed-contract end date.
-- A start date always filled together with one kind of end date belongs to that kind of contract.

SELECT 'dateofcredstart_739d'                                                    AS start_column,
       COUNT(*)                                                                  AS n_rows,
       ROUND(100.0 * COUNT(dateofcredend_289d) / COUNT(*), 1)::double precision  AS pct_with_active_end,
       ROUND(100.0 * COUNT(dateofcredend_353d) / COUNT(*), 1)::double precision  AS pct_with_closed_end
FROM raw.credit_bureau_a_1
WHERE dateofcredstart_739d IS NOT NULL
UNION ALL
SELECT 'dateofcredstart_181d',
       COUNT(*),
       ROUND(100.0 * COUNT(dateofcredend_289d) / COUNT(*), 1)::double precision,
       ROUND(100.0 * COUNT(dateofcredend_353d) / COUNT(*), 1)::double precision
FROM raw.credit_bureau_a_1
WHERE dateofcredstart_181d IS NOT NULL;