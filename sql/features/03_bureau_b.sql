-- Credit bureau b (credit_bureau_b_1 contracts, credit_bureau_b_2 monthly payments): one row per case.
-- A second bureau consulted for about 2.4% of cases. One contract per row (no side-by-side sets),
-- so contracts are counted as rows. Reads only the cleaning views: contracts dated after the decision
-- are dropped (with their payment rows), payment months in or after the decision month are dropped,
-- non-zero worst values dated in or after the decision month are NULL.
-- Kept simple on purpose (low coverage): no per-value category counts. The most recent contract's
-- categories are used as they are.
-- No semicolons inside comments: build_features splits this file on them.

DROP TABLE IF EXISTS features.agg_bureau_b;

CREATE TABLE features.agg_bureau_b AS
WITH contracts AS (
    SELECT case_id,
           COUNT(num_group1)                                            AS bb_n_contracts,
           COUNT(*) FILTER (WHERE contractdate_551d <= 365)             AS bb_n_contracts_365d,
           MIN(contractdate_551d)                                       AS bb_days_since_last_contract,
           MAX(contractdate_551d)                                       AS bb_days_since_first_contract,
           MIN(contractmaturitydate_151d)                               AS bb_maturity_days_min,
           MAX(contractmaturitydate_151d)                               AS bb_maturity_days_max,
           MAX(dpd_550p)                                                AS bb_dpd_550_max,
           MAX(dpd_733p)                                                AS bb_dpd_733_max,
           COUNT(*) FILTER (WHERE dpd_550p > 0 OR dpd_733p > 0)         AS bb_n_dpd_positive,
           MAX(dpdmax_851p)                                             AS bb_dpdmax_max,
           MIN(dpdmaxdate_742t) FILTER (WHERE dpdmax_851p > 0)          AS bb_days_since_worst_dpd,
           MAX(pmtdaysoverdue_1135p)                                    AS bb_pmtdaysoverdue_max,
           MAX(overdueamountmax_950a)                                   AS bb_overduemax_max,
           MAX(maxdebtpduevalodued_3940955a)                            AS bb_max_debt_pastdue_max,
           SUM(debtpastduevalue_732a)                                   AS bb_debt_pastdue_sum,
           SUM(debtvalue_227a)                                          AS bb_debt_sum,
           SUM(amount_1115a)                                            AS bb_amount_sum,
           SUM(installmentamount_644a)                                  AS bb_installment_644_sum,
           SUM(installmentamount_833a)                                  AS bb_installment_833_sum,
           SUM(instlamount_892a)                                        AS bb_instlamount_sum,
           SUM(totalamount_503a)                                        AS bb_total_503_sum,
           SUM(totalamount_881a)                                        AS bb_total_881_sum,
           SUM(residualamount_127a)                                     AS bb_residual_127_sum,
           SUM(residualamount_1093a)                                    AS bb_residual_1093_sum,
           SUM(residualamount_3940956a)                                 AS bb_residual_3940956_sum,
           MAX(credlmt_1052a)                                           AS bb_credlmt_1052_max,
           MAX(credlmt_228a)                                            AS bb_credlmt_228_max,
           MAX(credlmt_3940954a)                                        AS bb_credlmt_3940954_max,
           MAX(credquantity_1099l)                                      AS bb_credquantity_1099_max,
           MAX(credquantity_984l)                                       AS bb_credquantity_984_max,
           SUM(numberofinstls_810l)                                     AS bb_instls_sum,
           SUM(pmtnumpending_403l)                                      AS bb_pending_instls_sum,
           MAX(interestrateyearly_538l)                                 AS bb_interestrate_max,
           MAX(interesteffectiverate_369l)                              AS bb_effectiverate_max,
           COUNT(DISTINCT credor_3940957m)                              AS bb_n_creditors,
           COUNT(*) FILTER (WHERE credor_3940957m = 'b619fa46')         AS bb_n_creditor_b619fa46
    FROM (SELECT case_id FROM raw.base) AS b
    LEFT JOIN features.clean_credit_bureau_b_1 USING (case_id)
    GROUP BY case_id
),
last_contract AS (   -- the most recent remaining contract
    SELECT DISTINCT ON (case_id)
           case_id,
           contracttype_653m            AS bb_last_contracttype,
           contractst_516m              AS bb_last_status,
           classificationofcontr_1114m  AS bb_last_classification,
           purposeofcred_722m           AS bb_last_purpose,
           pmtmethod_731m               AS bb_last_pmtmethod,
           periodicityofpmts_997m       AS bb_last_periodicity
    FROM features.clean_credit_bureau_b_1
    ORDER BY case_id, contractdate_551d ASC NULLS LAST, num_group1
),
payments AS (
    SELECT case_id,
           COUNT(pmts_date_1107d)                                       AS bb_pay_n_months,
           MAX(pmts_dpdvalue_108p)                                      AS bb_pay_dpd_max,
           AVG(pmts_dpdvalue_108p)                                      AS bb_pay_dpd_mean,
           COUNT(*) FILTER (WHERE pmts_dpdvalue_108p > 0)               AS bb_pay_n_dpd_positive,
           COUNT(*) FILTER (WHERE pmts_dpdvalue_108p > 30)              AS bb_pay_n_dpd_over30,
           MAX(pmts_dpdvalue_108p) FILTER (WHERE pmts_date_1107d <= 365) AS bb_pay_dpd_max_365d,
           MIN(pmts_date_1107d) FILTER (WHERE pmts_dpdvalue_108p > 0)   AS bb_pay_days_since_dpd,
           MAX(pmts_pmtsoverdue_635a)                                   AS bb_pay_overdue_max
    FROM (SELECT case_id FROM raw.base) AS b
    LEFT JOIN features.clean_credit_bureau_b_2 USING (case_id)
    GROUP BY case_id
)
SELECT *,
       CASE WHEN bb_n_contracts > 0 THEN 1 ELSE 0 END::smallint AS has_bureau_b
FROM contracts
LEFT JOIN last_contract USING (case_id)
LEFT JOIN payments      USING (case_id);

ALTER TABLE features.agg_bureau_b ADD PRIMARY KEY (case_id);