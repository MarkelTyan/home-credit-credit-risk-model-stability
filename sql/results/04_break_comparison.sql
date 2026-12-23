-- Weekly Gini before (weeks up to 64) and after (from 70) the COVID break, per run.
-- Weeks 65-69 are the transition: few defaults, partly excluded from trend statistics.
SELECT w.run_id,
       ROUND(AVG(w.gini)         FILTER (WHERE w.week_num <= 64)::numeric, 4)             AS mean_pre,
       ROUND(stddev_pop(w.gini)  FILTER (WHERE w.week_num <= 64)::numeric, 4)             AS std_pre,
       ROUND(AVG(w.gini)         FILTER (WHERE w.week_num >= 70 AND w.used)::numeric, 4)  AS mean_post,
       ROUND(stddev_pop(w.gini)  FILTER (WHERE w.week_num >= 70 AND w.used)::numeric, 4)  AS std_post
FROM results.cv_weekly_gini AS w
JOIN results.experiment_runs AS r USING (run_id)
WHERE r.phase = :phase
GROUP BY w.run_id
ORDER BY w.run_id;