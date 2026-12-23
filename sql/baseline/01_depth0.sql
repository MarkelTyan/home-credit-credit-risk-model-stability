-- Depth-0 data for the baseline: one row per development case.
-- The column list is filled in by the notebook from information_schema
-- (every column of static_0 and static_cb_0 except case_id).
-- The holdout (weeks 79-91) is not read at all.
SELECT b.case_id,
       b.week_num,
       b.date_decision,
       b.target,
       {columns}
FROM raw.base AS b
LEFT JOIN raw.static_0    AS s  USING (case_id)
LEFT JOIN raw.static_cb_0 AS cb USING (case_id)
WHERE b.week_num < {first_holdout_week};