-- Week-by-week Gini gain of one run over another (same cases, so most noise cancels).
SELECT COUNT(*)                                       AS weeks,
       COUNT(*) FILTER (WHERE m.gini > b.gini)        AS weeks_better,
       ROUND(AVG(m.gini - b.gini)::numeric, 4)        AS mean_gain,
       ROUND(MIN(m.gini - b.gini)::numeric, 4)        AS worst_week_gain
FROM results.cv_weekly_gini AS m
JOIN results.cv_weekly_gini AS b USING (week_num)
WHERE m.run_id = :model_run
  AND b.run_id = :benchmark_run
  AND m.used;