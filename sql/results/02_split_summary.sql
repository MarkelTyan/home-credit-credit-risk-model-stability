-- Split assignment as saved, with default rates for development rows only.
-- The holdout's default rate is deliberately not computed.
SELECT s.sample,
       s.forward_block,
       MIN(s.week_num)                                                AS first_week,
       MAX(s.week_num)                                                AS last_week,
       COUNT(*)                                                       AS cases,
       ROUND(AVG(b.target) FILTER (WHERE s.sample = 'development'), 4) AS default_rate
FROM results.split_assignment AS s
JOIN raw.base AS b USING (case_id)
GROUP BY s.sample, s.forward_block
ORDER BY first_week;