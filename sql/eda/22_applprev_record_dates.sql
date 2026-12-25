-- Previous applications (applprev_1): which date marks a record, and what lies after the decision.
-- Development weeks only. Answers:
--   1. how often the creation date is missing or after the decision;
--   2. whether post-decision records are the most recent ones (record 0);
--   3. which other dates fall after the decision on records created before it;
--   4. whether records without a creation date carry later dates.
WITH a AS (
    SELECT p.num_group1, p.creationdate_885d, p.approvaldate_319d, p.dateactivated_425d,
           p.firstnonzeroinstldate_307d, p.dtlastpmt_581d, p.dtlastpmtallstes_3545839d,
           p.employedfrom_700d, b.date_decision
    FROM raw.applprev_1 AS p
    JOIN raw.base AS b USING (case_id)
    WHERE b.week_num < :first_holdout_week
)
SELECT COUNT(*)                                                                     AS records,
       COUNT(*) FILTER (WHERE creationdate_885d IS NULL)                            AS creation_missing,
       COUNT(*) FILTER (WHERE creationdate_885d > date_decision)                    AS created_after,
       COUNT(*) FILTER (WHERE creationdate_885d > date_decision AND num_group1 = 0) AS created_after_record_0,
       COUNT(*) FILTER (WHERE creationdate_885d <= date_decision
                          AND approvaldate_319d > date_decision)                    AS approved_after,
       COUNT(*) FILTER (WHERE creationdate_885d <= date_decision
                          AND dateactivated_425d > date_decision)                   AS activated_after,
       COUNT(*) FILTER (WHERE creationdate_885d <= date_decision
                          AND firstnonzeroinstldate_307d > date_decision)           AS first_instalment_after,
       COUNT(*) FILTER (WHERE creationdate_885d <= date_decision
                          AND dtlastpmt_581d > date_decision)                       AS last_payment_581_after,
       COUNT(*) FILTER (WHERE creationdate_885d <= date_decision
                          AND dtlastpmtallstes_3545839d > date_decision)            AS last_payment_3545839_after,
       COUNT(*) FILTER (WHERE creationdate_885d <= date_decision
                          AND employedfrom_700d > date_decision)                    AS employed_after,
       COUNT(*) FILTER (WHERE creationdate_885d IS NULL
                          AND GREATEST(approvaldate_319d, dateactivated_425d,
                                       dtlastpmt_581d, dtlastpmtallstes_3545839d) > date_decision)
                                                                                    AS no_creation_later_dates
FROM a;