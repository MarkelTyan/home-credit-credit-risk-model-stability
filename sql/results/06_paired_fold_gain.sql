-- Fold-by-fold Gini gain of one run over another (the decision rule uses this, not weeks:
-- all weeks of a fold are scored by the same model, so they are not independent).
SELECT COUNT(*)                                  AS folds,
       COUNT(*) FILTER (WHERE m.gini > b.gini)   AS folds_better,
       ROUND(AVG(m.gini - b.gini)::numeric, 4)   AS mean_gain,
       ROUND(MIN(m.gini - b.gini)::numeric, 4)   AS worst_fold_gain
FROM results.cv_fold_metrics AS m
JOIN results.cv_fold_metrics AS b USING (fold)
WHERE m.run_id = :model_run
  AND b.run_id = :benchmark_run;