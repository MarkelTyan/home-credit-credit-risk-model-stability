-- Same as 18a for a date column: days between the case's latest date and the decision
-- (positive = before the decision). Dates after the decision are kept on purpose: this
-- measures the column as it is, leaks included.

SELECT b.week_num,
       b.target,
       (b.date_decision - v.latest)::double precision AS value
FROM raw.base AS b
JOIN (SELECT case_id, MAX({column}) AS latest
      FROM {table}
      GROUP BY case_id) AS v USING (case_id)
WHERE b.week_num <= 78
  AND v.latest IS NOT NULL;