-- Same as 18a for a true/false column: 1 if any of the case's records is true, else 0.

SELECT b.week_num,
       b.target,
       v.value
FROM raw.base AS b
JOIN (SELECT case_id, MAX({column}::int)::double precision AS value
      FROM {table}
      GROUP BY case_id) AS v USING (case_id)
WHERE b.week_num <= 78
  AND v.value IS NOT NULL;