-- The client's accounts with the lender (debitcard_1, deposit_1, other_1): one row per case.
-- Three small tables built and tested as one group.
-- Cards and deposits opened after the decision are already dropped (cleaning views). other_1 has no date.
-- Residual risk: balances and turnovers over "the last 180 / 30 days" may be measured at capture.
-- other_1 coverage drifts over time: on the stability check list.
-- Each source table gets its own has_<table> flag (null convention).
-- No semicolons inside comments: build_features splits this file on them.

DROP TABLE IF EXISTS features.agg_accounts;

CREATE TABLE features.agg_accounts AS
WITH cards AS (
    SELECT case_id,
           COUNT(num_group1)                                   AS ac_n_debitcards,
           MIN(openingdate_857d)                               AS ac_days_since_last_card,
           MAX(openingdate_857d)                               AS ac_days_since_first_card,
           SUM(last180dayaveragebalance_704a)                  AS ac_card_balance_180d_sum,
           SUM(last180dayturnover_1134a)                       AS ac_card_turnover_180d_sum,
           SUM(last30dayturnover_651a)                         AS ac_card_turnover_30d_sum
    FROM (SELECT case_id FROM raw.base) AS b
    LEFT JOIN features.clean_debitcard_1 USING (case_id)
    GROUP BY case_id
),
deposits AS (
    SELECT case_id,
           COUNT(num_group1)                                   AS ac_n_deposits,
           COUNT(*) FILTER (WHERE contractenddate_991d < 0)    AS ac_n_deposits_running,
           SUM(amount_416a)                                    AS ac_deposit_amount_sum,
           MAX(amount_416a)                                    AS ac_deposit_amount_max,
           MIN(openingdate_313d)                               AS ac_days_since_last_deposit
    FROM (SELECT case_id FROM raw.base) AS b
    LEFT JOIN features.clean_deposit_1 USING (case_id)
    GROUP BY case_id
),
other AS (
    SELECT case_id,
           COUNT(num_group1)                                   AS ac_n_other,
           SUM(amtdebitincoming_4809443a)                      AS ac_debit_incoming_sum,
           SUM(amtdebitoutgoing_4809440a)                      AS ac_debit_outgoing_sum,
           SUM(amtdepositbalance_4809441a)                     AS ac_deposit_balance_sum,
           SUM(amtdepositincoming_4809444a)                    AS ac_deposit_incoming_sum,
           SUM(amtdepositoutgoing_4809442a)                    AS ac_deposit_outgoing_sum
    FROM (SELECT case_id FROM raw.base) AS b
    LEFT JOIN features.clean_other_1 USING (case_id)
    GROUP BY case_id
)
SELECT *,
       CASE WHEN ac_n_debitcards > 0 THEN 1 ELSE 0 END::smallint AS has_debitcard,
       CASE WHEN ac_n_deposits   > 0 THEN 1 ELSE 0 END::smallint AS has_deposit,
       CASE WHEN ac_n_other      > 0 THEN 1 ELSE 0 END::smallint AS has_other
FROM cards
LEFT JOIN deposits USING (case_id)
LEFT JOIN other    USING (case_id);

ALTER TABLE features.agg_accounts ADD PRIMARY KEY (case_id);