-- Active bureau contracts (started on or before the decision): do "current" values (as of the contract's
-- last update) predict default more strongly when the update came after the decision?
-- If they were measured before the decision, the timing of the update would not matter.
-- A leak shows as more contracts overdue, and a larger default-rate ratio, the later the update.
-- Development weeks, 10% sample of cases.
WITH c AS (
    SELECT b.target,
           CASE WHEN t.lastupdate_1112d <= b.date_decision      THEN '1 on or before the decision'
                WHEN t.lastupdate_1112d <= b.date_decision + 7  THEN '2 1-7 days after'
                WHEN t.lastupdate_1112d <= b.date_decision + 14 THEN '3 8-14 days after'
                ELSE                                                 '4 more than 14 days after' END AS update_timing,
           t.overdueamount_659a > 0 AS overdue_now
    FROM raw.credit_bureau_a_1 AS t
    JOIN raw.base AS b USING (case_id)
    WHERE b.week_num < :first_holdout_week
      AND t.case_id % 10 = 0
      AND t.dateofcredstart_739d <= b.date_decision
      AND t.lastupdate_1112d IS NOT NULL
      AND t.overdueamount_659a IS NOT NULL
)
SELECT update_timing,
       COUNT(*)                                                                       AS contracts,
       ROUND(100.0 * AVG(overdue_now::int), 2)::double precision                      AS pct_overdue_now,
       ROUND(100.0 * AVG(target) FILTER (WHERE overdue_now), 2)::double precision     AS default_rate_overdue,
       ROUND(100.0 * AVG(target) FILTER (WHERE NOT overdue_now), 2)::double precision AS default_rate_not_overdue,
       ROUND((AVG(target) FILTER (WHERE overdue_now)
              / NULLIF(AVG(target) FILTER (WHERE NOT overdue_now), 0))::numeric, 2)::double precision AS ratio
FROM c
GROUP BY 1
ORDER BY 1;