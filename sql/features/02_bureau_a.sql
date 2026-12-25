-- Credit bureau a (credit_bureau_a_1 contracts, credit_bureau_a_2 monthly payments): one row per case.
-- Reads only the cleaning views. There, each row holds an active and a closed contract side by side
-- (two column sets). Contracts started after the decision and closed contracts closed after it are NULL,
-- non-zero worst-arrears values dated in or after the decision month are NULL, and payment months in or
-- after the decision month are NULL. Dates are days before the decision (smaller = more recent,
-- negative = planned, in the future).
-- Contracts are counted from start dates, never rows: half the rows of credit_bureau_a_1 are empty padding.
-- Counted category values: at least 2% of non-missing values. Status and subject role have
-- one dominant value, so the count of other values is used.
-- Family B totals (718a, 668a) and current debt (525a, 47a) repeat on every row of a case: MAX, never SUM.
-- No semicolons inside comments: build_features splits this file on them.

DROP TABLE IF EXISTS features.agg_bureau_a;

CREATE TABLE features.agg_bureau_a AS
WITH contracts AS (
    SELECT case_id,
           -- active contracts
           COUNT(dateofcredstart_739d)                                       AS ba_n_active,
           COUNT(*) FILTER (WHERE dateofcredstart_739d <= 365)               AS ba_n_active_started_365d,
           MIN(dateofcredstart_739d)                                         AS ba_active_days_since_last_start,
           MAX(dateofcredstart_739d)                                         AS ba_active_days_since_first_start,
           MIN(dateofcredend_289d)                                           AS ba_active_end_days_min,
           MAX(dateofcredend_289d)                                           AS ba_active_end_days_max,
           MAX(dpdmax_139p)                                                  AS ba_active_dpdmax_max,
           COUNT(*) FILTER (WHERE dpdmax_139p > 0)                           AS ba_active_n_dpd_positive,
           MIN(dpdmaxdate_596t) FILTER (WHERE dpdmax_139p > 0)               AS ba_active_days_since_worst_dpd,
           SUM(overdueamount_659a)                                           AS ba_active_overdue_sum,
           MAX(overdueamount_659a)                                           AS ba_active_overdue_max,
           COUNT(*) FILTER (WHERE overdueamount_659a > 0)                    AS ba_active_n_overdue_positive,
           MAX(overdueamountmax_155a)                                        AS ba_active_overduemax_max,
           MAX(overdueamountmax2_14a)                                        AS ba_active_overduemax2_max,
           SUM(numberofoverdueinstls_725l)                                   AS ba_active_overdue_instls_sum,
           MAX(numberofoverdueinstlmax_1039l)                                AS ba_active_overdue_instls_max,
           SUM(monthlyinstlamount_332a)                                      AS ba_active_monthly_instl_sum,
           SUM(instlamount_768a)                                             AS ba_active_instl_sum,
           SUM(outstandingamount_362a)                                       AS ba_active_outstanding_sum,
           SUM(totalamount_996a)                                             AS ba_active_total_sum,
           SUM(residualamount_856a)                                          AS ba_active_residual_sum,
           SUM(credlmt_935a)                                                 AS ba_active_credlmt_sum,
           MAX(credlmt_935a)                                                 AS ba_active_credlmt_max,
           SUM(numberofinstls_320l)                                          AS ba_active_instls_sum,
           SUM(numberofoutstandinstls_59l)                                   AS ba_active_outstanding_instls_sum,
           MAX(nominalrate_281l)                                             AS ba_active_nominalrate_max,
           MAX(annualeffectiverate_63l)                                      AS ba_active_effectiverate_max,
           COUNT(*) FILTER (WHERE prolongationcount_599l > 0)                AS ba_active_n_prolonged,
           SUM(contractsum_5085717l)                                         AS ba_active_contractsum_sum,
           COUNT(*) FILTER (WHERE classificationofcontr_13m = 'ea6782cc')    AS ba_active_n_class_ea6782cc,
           COUNT(*) FILTER (WHERE classificationofcontr_13m = '01f63ac8')    AS ba_active_n_class_01f63ac8,
           COUNT(*) FILTER (WHERE classificationofcontr_13m = '00135d9c')    AS ba_active_n_class_00135d9c,
           COUNT(*) FILTER (WHERE contractst_545m <> '7241344e')             AS ba_active_n_status_other,
           COUNT(*) FILTER (WHERE purposeofcred_426m = '60c73645')           AS ba_active_n_purpose_60c73645,
           COUNT(*) FILTER (WHERE purposeofcred_426m = '96a8fdfe')           AS ba_active_n_purpose_96a8fdfe,
           COUNT(DISTINCT financialinstitution_591m)                         AS ba_active_n_lenders,
           COUNT(*) FILTER (WHERE financialinstitution_591m = 'Home Credit') AS ba_active_n_home_credit,
           -- closed contracts
           COUNT(dateofcredstart_181d)                                       AS ba_n_closed,
           COUNT(*) FILTER (WHERE dateofrealrepmt_138d <= 365)               AS ba_n_closed_365d,
           MIN(dateofrealrepmt_138d)                                         AS ba_closed_days_since_last_closure,
           MIN(dateofcredstart_181d)                                         AS ba_closed_days_since_last_start,
           MAX(dateofcredstart_181d)                                         AS ba_closed_days_since_first_start,
           AVG(dateofrealrepmt_138d - dateofcredend_353d)                    AS ba_closed_days_early_mean,
           MAX(dpdmax_757p)                                                  AS ba_closed_dpdmax_max,
           COUNT(*) FILTER (WHERE dpdmax_757p > 0)                           AS ba_closed_n_dpd_positive,
           MIN(dpdmaxdate_896t) FILTER (WHERE dpdmax_757p > 0)               AS ba_closed_days_since_worst_dpd,
           SUM(overdueamount_31a)                                            AS ba_closed_overdue_sum,
           MAX(overdueamountmax_35a)                                         AS ba_closed_overduemax_max,
           MAX(overdueamountmax2_398a)                                       AS ba_closed_overduemax2_max,
           SUM(numberofoverdueinstls_834l)                                   AS ba_closed_overdue_instls_sum,
           MAX(numberofoverdueinstlmax_1151l)                                AS ba_closed_overdue_instls_max,
           SUM(monthlyinstlamount_674a)                                      AS ba_closed_monthly_instl_sum,
           SUM(instlamount_852a)                                             AS ba_closed_instl_sum,
           SUM(outstandingamount_354a)                                       AS ba_closed_outstanding_sum,
           SUM(totalamount_6a)                                               AS ba_closed_total_sum,
           SUM(residualamount_488a)                                          AS ba_closed_residual_sum,
           MAX(credlmt_230a)                                                 AS ba_closed_credlmt_max,
           SUM(numberofinstls_229l)                                          AS ba_closed_instls_sum,
           SUM(numberofoutstandinstls_520l)                                  AS ba_closed_outstanding_instls_sum,
           MAX(nominalrate_498l)                                             AS ba_closed_nominalrate_max,
           MAX(annualeffectiverate_199l)                                     AS ba_closed_effectiverate_max,
           COUNT(*) FILTER (WHERE prolongationcount_1120l > 0)               AS ba_closed_n_prolonged,
           COUNT(*) FILTER (WHERE classificationofcontr_400m = 'ea6782cc')   AS ba_closed_n_class_ea6782cc,
           COUNT(*) FILTER (WHERE classificationofcontr_400m = '01f63ac8')   AS ba_closed_n_class_01f63ac8,
           COUNT(*) FILTER (WHERE classificationofcontr_400m = '00135d9c')   AS ba_closed_n_class_00135d9c,
           COUNT(*) FILTER (WHERE classificationofcontr_400m = '42a42e75')   AS ba_closed_n_class_42a42e75,
           COUNT(*) FILTER (WHERE contractst_964m <> '7241344e')             AS ba_closed_n_status_other,
           COUNT(*) FILTER (WHERE purposeofcred_874m = '60c73645')           AS ba_closed_n_purpose_60c73645,
           COUNT(*) FILTER (WHERE purposeofcred_874m = '96a8fdfe')           AS ba_closed_n_purpose_96a8fdfe,
           COUNT(*) FILTER (WHERE purposeofcred_874m = '5065c2b8')           AS ba_closed_n_purpose_5065c2b8,
           COUNT(DISTINCT financialinstitution_382m)                         AS ba_closed_n_lenders,
           COUNT(*) FILTER (WHERE financialinstitution_382m = 'Home Credit') AS ba_closed_n_home_credit,
           -- client-level summaries (families A and B, current debt)
           MAX(numberofcontrsvalue_258l)                                     AS ba_family_a_contracts_max,
           SUM(numberofcontrsvalue_258l)                                     AS ba_family_a_contracts_sum,
           MAX(totaldebtoverduevalue_178a)                                   AS ba_family_a_overdue_total_max,
           MAX(totaloutstanddebtvalue_39a)                                   AS ba_family_a_outstanding_total_max,
           SUM(totaloutstanddebtvalue_39a)                                   AS ba_family_a_outstanding_total_sum,
           COUNT(*) FILTER (WHERE subjectrole_182m <> 'ab3c25cf')            AS ba_family_a_n_role_other,
           MAX(numberofcontrsvalue_358l)                                     AS ba_family_b_contracts_max,
           SUM(numberofcontrsvalue_358l)                                     AS ba_family_b_contracts_sum,
           MAX(totaldebtoverduevalue_718a)                                   AS ba_family_b_overdue_total_max,
           MAX(totaloutstanddebtvalue_668a)                                  AS ba_family_b_outstanding_total_max,
           COUNT(*) FILTER (WHERE subjectrole_93m <> 'ab3c25cf')             AS ba_family_b_n_role_other,
           MAX(debtoutstand_525a)                                            AS ba_current_debt_outstanding,
           MAX(debtoverdue_47a)                                              AS ba_current_debt_overdue
    FROM (SELECT case_id FROM raw.base) AS b
    LEFT JOIN features.clean_credit_bureau_a_1 USING (case_id)
    GROUP BY case_id
),
payments AS (
    SELECT case_id,
           -- active contracts: months before the decision month
           COUNT(pmtsdate_1139t)                                             AS ba_pay_active_n_months,
           MAX(pmts_dpd_1073p)                                               AS ba_pay_active_dpd_max,
           AVG(pmts_dpd_1073p)                                               AS ba_pay_active_dpd_mean,
           COUNT(*) FILTER (WHERE pmts_dpd_1073p > 0)                        AS ba_pay_active_n_dpd_positive,
           COUNT(*) FILTER (WHERE pmts_dpd_1073p > 30)                       AS ba_pay_active_n_dpd_over30,
           MAX(pmts_dpd_1073p) FILTER (WHERE pmtsdate_1139t <= 365)          AS ba_pay_active_dpd_max_365d,
           MIN(pmtsdate_1139t) FILTER (WHERE pmts_dpd_1073p > 0)             AS ba_pay_active_days_since_dpd,
           MAX(pmts_overdue_1140a)                                           AS ba_pay_active_overdue_max,
           COUNT(collater_valueofguarantee_1124l)                            AS ba_pay_active_n_collateral,
           MAX(collater_valueofguarantee_1124l)                              AS ba_pay_active_collateral_max,
           -- closed contracts
           COUNT(pmtsdate_507t)                                              AS ba_pay_closed_n_months,
           MAX(pmts_dpd_303p)                                                AS ba_pay_closed_dpd_max,
           AVG(pmts_dpd_303p)                                                AS ba_pay_closed_dpd_mean,
           COUNT(*) FILTER (WHERE pmts_dpd_303p > 0)                         AS ba_pay_closed_n_dpd_positive,
           COUNT(*) FILTER (WHERE pmts_dpd_303p > 30)                        AS ba_pay_closed_n_dpd_over30,
           MAX(pmts_dpd_303p) FILTER (WHERE pmtsdate_507t <= 365)            AS ba_pay_closed_dpd_max_365d,
           MIN(pmtsdate_507t) FILTER (WHERE pmts_dpd_303p > 0)               AS ba_pay_closed_days_since_dpd,
           MAX(pmts_overdue_1152a)                                           AS ba_pay_closed_overdue_max,
           COUNT(collater_valueofguarantee_876l)                             AS ba_pay_closed_n_collateral,
           MAX(collater_valueofguarantee_876l)                               AS ba_pay_closed_collateral_max
    FROM (SELECT case_id FROM raw.base) AS b
    LEFT JOIN features.clean_credit_bureau_a_2 USING (case_id)
    GROUP BY case_id
)
SELECT *,
       CASE WHEN ba_n_active + ba_n_closed > 0 THEN 1 ELSE 0 END::smallint AS has_bureau_a
FROM contracts
LEFT JOIN payments USING (case_id);

ALTER TABLE features.agg_bureau_a ADD PRIMARY KEY (case_id);