-- Previous applications with this lender (applprev_1, applprev_2): one row per case.
-- Reads only the cleaning views: applications created after the decision are already dropped
-- (applprev_2 rows follow their application), and dates are days before the decision
-- (smaller = more recent).
-- Counted category values: those with at least 2% of non-missing values (sql/eda/23_value_counts.sql).
-- Not used: childnum_21l, familystate_726l (protected), district_544m (location proxy),
-- profession_152m and cacccardblochreas_147m (98.9% or more missing).
-- Every aggregation starts from raw.base LEFT JOIN, so counts are 0 for cases without records.
-- No semicolons inside comments: build_features splits this file on them.

DROP TABLE IF EXISTS features.agg_applprev;

CREATE TABLE features.agg_applprev AS
WITH apps AS (
    SELECT case_id,
           -- volume and timing
           COUNT(num_group1)                                            AS ap_n_applications,
           COUNT(*) FILTER (WHERE creationdate_885d <= 30)              AS ap_n_applications_30d,
           COUNT(*) FILTER (WHERE creationdate_885d <= 90)              AS ap_n_applications_90d,
           COUNT(*) FILTER (WHERE creationdate_885d <= 365)             AS ap_n_applications_365d,
           MIN(creationdate_885d)                                       AS ap_days_since_last_application,
           MAX(creationdate_885d)                                       AS ap_days_since_first_application,
           MIN(approvaldate_319d)                                       AS ap_days_since_last_approval,
           COUNT(*) FILTER (WHERE approvaldate_319d <= 365)             AS ap_n_approvals_365d,
           MIN(dateactivated_425d)                                      AS ap_days_since_last_activation,
           MIN(dtlastpmt_581d)                                          AS ap_days_since_last_payment_581,
           MIN(dtlastpmtallstes_3545839d)                               AS ap_days_since_last_payment_3545839,
           -- outcome and product: one count per frequent value
           COUNT(*) FILTER (WHERE status_219l = 'D')                    AS ap_n_status_d,
           COUNT(*) FILTER (WHERE status_219l = 'K')                    AS ap_n_status_k,
           COUNT(*) FILTER (WHERE status_219l = 'A')                    AS ap_n_status_a,
           COUNT(*) FILTER (WHERE status_219l = 'T')                    AS ap_n_status_t,
           COUNT(*) FILTER (WHERE credacc_status_367l = 'AC')           AS ap_n_account_ac,
           COUNT(*) FILTER (WHERE credacc_status_367l = 'CL')           AS ap_n_account_cl,
           COUNT(*) FILTER (WHERE credacc_status_367l = 'CA')           AS ap_n_account_ca,
           COUNT(*) FILTER (WHERE credtype_587l = 'COL')                AS ap_n_credtype_col,
           COUNT(*) FILTER (WHERE credtype_587l = 'CAL')                AS ap_n_credtype_cal,
           COUNT(*) FILTER (WHERE credtype_587l = 'REL')                AS ap_n_credtype_rel,
           COUNT(*) FILTER (WHERE inittransactioncode_279l = 'POS')     AS ap_n_init_pos,
           COUNT(*) FILTER (WHERE inittransactioncode_279l = 'CASH')    AS ap_n_init_cash,
           COUNT(*) FILTER (WHERE inittransactioncode_279l = 'NDF')     AS ap_n_init_ndf,
           COUNT(*) FILTER (WHERE postype_4733339m = 'P177_117_192')    AS ap_n_postype_p177_117_192,
           COUNT(*) FILTER (WHERE postype_4733339m = 'P46_145_78')      AS ap_n_postype_p46_145_78,
           COUNT(*) FILTER (WHERE postype_4733339m = 'P149_40_170')     AS ap_n_postype_p149_40_170,
           COUNT(*) FILTER (WHERE postype_4733339m = 'P60_146_156')     AS ap_n_postype_p60_146_156,
           COUNT(*) FILTER (WHERE postype_4733339m = 'P67_102_161')     AS ap_n_postype_p67_102_161,
           COUNT(*) FILTER (WHERE cancelreason_3545846m = 'P94_109_143') AS ap_n_cancel_p94_109_143,
           COUNT(*) FILTER (WHERE cancelreason_3545846m = 'P30_86_84')   AS ap_n_cancel_p30_86_84,
           COUNT(*) FILTER (WHERE cancelreason_3545846m = 'P180_60_137') AS ap_n_cancel_p180_60_137,
           COUNT(*) FILTER (WHERE cancelreason_3545846m = 'P73_130_169') AS ap_n_cancel_p73_130_169,
           COUNT(*) FILTER (WHERE cancelreason_3545846m = 'P198_89_166') AS ap_n_cancel_p198_89_166,
           COUNT(*) FILTER (WHERE cancelreason_3545846m = 'P85_114_140') AS ap_n_cancel_p85_114_140,
           COUNT(*) FILTER (WHERE rejectreason_755m = 'P94_109_143')     AS ap_n_reject_p94_109_143,
           COUNT(*) FILTER (WHERE rejectreason_755m = 'P99_56_166')      AS ap_n_reject_p99_56_166,
           COUNT(*) FILTER (WHERE rejectreason_755m = 'P45_84_106')      AS ap_n_reject_p45_84_106,
           COUNT(*) FILTER (WHERE rejectreason_755m = 'P198_131_9')      AS ap_n_reject_p198_131_9,
           COUNT(*) FILTER (WHERE rejectreasonclient_4145042m = 'P94_109_143') AS ap_n_clientreject_p94_109_143,
           COUNT(*) FILTER (WHERE rejectreasonclient_4145042m = 'P30_86_84')   AS ap_n_clientreject_p30_86_84,
           COUNT(*) FILTER (WHERE isbidproduct_390l)                    AS ap_n_bid_product,
           COUNT(*) FILTER (WHERE isdebitcard_527l)                     AS ap_n_debit_card,
           -- amounts
           MAX(credamount_590a)                                         AS ap_credamount_max,
           AVG(credamount_590a)                                         AS ap_credamount_mean,
           SUM(credamount_590a)                                         AS ap_credamount_sum,
           MAX(annuity_853a)                                            AS ap_annuity_max,
           AVG(annuity_853a)                                            AS ap_annuity_mean,
           AVG(downpmt_134a)                                            AS ap_downpmt_mean,
           MAX(currdebt_94a)                                            AS ap_currdebt_max,
           SUM(currdebt_94a)                                            AS ap_currdebt_sum,
           MAX(outstandingdebt_522a)                                    AS ap_outstandingdebt_max,
           SUM(outstandingdebt_522a)                                    AS ap_outstandingdebt_sum,
           MAX(credacc_credlmt_575a)                                    AS ap_credlmt_max,
           MAX(credacc_actualbalance_314a)                              AS ap_actualbalance_max,
           MAX(credacc_maxhisbal_375a)                                  AS ap_maxhisbal_max,
           MIN(credacc_minhisbal_90a)                                   AS ap_minhisbal_min,
           MAX(revolvingaccount_394a)                                   AS ap_revolvingaccount_max,
           AVG(mainoccupationinc_437a)                                  AS ap_income_mean,
           MAX(byoccupationinc_3656910l)                                AS ap_byoccupationinc_max,
           -- payment behaviour and terms
           MAX(actualdpd_943p)                                          AS ap_actualdpd_max,
           AVG(actualdpd_943p)                                          AS ap_actualdpd_mean,
           COUNT(*) FILTER (WHERE actualdpd_943p > 0)                   AS ap_n_actualdpd_positive,
           MAX(maxdpdtolerance_577p)                                    AS ap_maxdpdtolerance_max,
           COUNT(*) FILTER (WHERE maxdpdtolerance_577p > 0)             AS ap_n_maxdpdtolerance_positive,
           AVG(tenor_203l)                                              AS ap_tenor_mean,
           AVG(pmtnum_8l)                                               AS ap_pmtnum_mean,
           SUM(credacc_transactions_402l)                               AS ap_transactions_sum
    FROM (SELECT case_id FROM raw.base) AS b
    LEFT JOIN features.clean_applprev_1 USING (case_id)
    GROUP BY case_id
),
last_app AS (   -- the most recent remaining application: by creation date, not num_group1
    SELECT DISTINCT ON (case_id)
           case_id,
           status_219l                 AS ap_last_status,
           credtype_587l               AS ap_last_credtype,
           inittransactioncode_279l    AS ap_last_inittransactioncode,
           cancelreason_3545846m       AS ap_last_cancelreason,
           rejectreason_755m           AS ap_last_rejectreason,
           education_1138m             AS ap_last_education,
           credamount_590a             AS ap_last_credamount,
           annuity_853a                AS ap_last_annuity,
           tenor_203l                  AS ap_last_tenor,
           mainoccupationinc_437a      AS ap_last_income,
           actualdpd_943p              AS ap_last_actualdpd,
           employedfrom_700d           AS ap_last_days_employed
    FROM features.clean_applprev_1
    ORDER BY case_id, creationdate_885d ASC NULLS LAST, num_group1
),
details AS (    -- applprev_2: cards and contacts of the remaining applications
    SELECT case_id,
           COUNT(*) FILTER (WHERE credacc_cards_status_52l = 'ACTIVE')     AS ap_n_cards_active,
           COUNT(*) FILTER (WHERE credacc_cards_status_52l = 'CANCELLED')  AS ap_n_cards_cancelled,
           COUNT(*) FILTER (WHERE credacc_cards_status_52l = 'INACTIVE')   AS ap_n_cards_inactive,
           COUNT(*) FILTER (WHERE conts_type_509l = 'PRIMARY_MOBILE')      AS ap_n_contacts_primary_mobile,
           COUNT(*) FILTER (WHERE conts_type_509l = 'HOME_PHONE')          AS ap_n_contacts_home_phone,
           COUNT(*) FILTER (WHERE conts_type_509l = 'EMPLOYMENT_PHONE')    AS ap_n_contacts_employment_phone,
           COUNT(*) FILTER (WHERE conts_type_509l = 'PHONE')               AS ap_n_contacts_phone,
           COUNT(*) FILTER (WHERE conts_type_509l = 'PRIMARY_EMAIL')       AS ap_n_contacts_primary_email,
           COUNT(DISTINCT conts_type_509l)                                 AS ap_n_contact_types
    FROM (SELECT case_id FROM raw.base) AS b
    LEFT JOIN features.clean_applprev_2 USING (case_id)
    GROUP BY case_id
)
SELECT *,
       CASE WHEN ap_n_applications > 0 THEN 1 ELSE 0 END::smallint AS has_applprev
FROM apps
LEFT JOIN last_app USING (case_id)
LEFT JOIN details  USING (case_id);

ALTER TABLE features.agg_applprev ADD PRIMARY KEY (case_id);