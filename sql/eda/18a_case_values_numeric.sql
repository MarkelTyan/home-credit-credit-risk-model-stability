-- One value per development case (weeks 0-78) for ONE numeric column, with the target:
-- the value itself for depth-0 tables, the maximum over the case's records for depth-1/2.
-- Cases without a value are left out (coverage is computed in the notebook).

SELECT b.week_num,
       b.target,
       v.value
FROM raw.base AS b
JOIN (SELECT case_id, MAX({column})::double precision AS value
      FROM {table}
      GROUP BY case_id) AS v USING (case_id)
WHERE b.week_num <= 78
  AND v.value IS NOT NULL;