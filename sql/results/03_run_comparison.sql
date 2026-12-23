-- Forward-chaining results per run of one phase: fold Ginis side by side, then the summary.
SELECT r.run_id,
       r.model,
       r.n_features,
       ROUND(MAX(f.gini) FILTER (WHERE f.fold = 'forward_39_48')::numeric, 4) AS gini_39_48,
       ROUND(MAX(f.gini) FILTER (WHERE f.fold = 'forward_49_58')::numeric, 4) AS gini_49_58,
       ROUND(MAX(f.gini) FILTER (WHERE f.fold = 'forward_59_68')::numeric, 4) AS gini_59_68,
       ROUND(MAX(f.gini) FILTER (WHERE f.fold = 'forward_69_78')::numeric, 4) AS gini_69_78,
       ROUND(r.gini_mean::numeric, 4)                AS gini_mean,
       ROUND(r.ks_mean::numeric, 4)                  AS ks_mean,
       ROUND(r.weekly_gini_residual_std::numeric, 4) AS weekly_residual_std,
       SUM(f.train_seconds)::int                     AS train_seconds
FROM results.experiment_runs AS r
JOIN results.cv_fold_metrics AS f USING (run_id)
WHERE r.phase = :phase
GROUP BY r.run_id
ORDER BY r.gini_mean DESC;