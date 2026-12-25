-- Domain features: ratios and shares across groups, from one applicant's own values.
-- Reads the group tables (already cleaned and timing-filtered), so this file must run after them
-- and be rebuilt whenever one of them is.
-- Division by zero -> NULL (NULLIF). Income: pe_income (person_1, 100% filled).
-- One exception to "never COALESCE": in dm_total_instalments_to_income, no bureau contracts
-- means no known bureau instalments, so the bureau sum counts as 0 there.
-- No semicolons inside comments: build_features splits this file on them.

DROP TABLE IF EXISTS features.agg_domain;

CREATE TABLE features.agg_domain AS
SELECT d.case_id,
       -- affordability of this loan
       d.annuity_780a    / NULLIF(p.pe_income, 0)                                   AS dm_annuity_to_income,
       d.credamount_770a / NULLIF(p.pe_income, 0)                                   AS dm_credit_to_income,
       d.credamount_770a / NULLIF(d.annuity_780a, 0)                                AS dm_credit_to_annuity,
       d.credamount_770a / NULLIF(d.price_1097a, 0)                                 AS dm_credit_to_price,
       d.downpmt_116a    / NULLIF(d.price_1097a, 0)                                 AS dm_downpayment_share,
       -- total burden: this loan plus active bureau contracts
       (d.annuity_780a + COALESCE(a.ba_active_monthly_instl_sum, 0))
           / NULLIF(p.pe_income, 0)                                                 AS dm_total_instalments_to_income,
       a.ba_active_outstanding_sum / NULLIF(p.pe_income, 0)                         AS dm_bureau_outstanding_to_income,
       a.ba_active_overdue_sum     / NULLIF(a.ba_active_outstanding_sum, 0)         AS dm_bureau_overdue_share,
       -- payment history as shares
       (a.ba_active_n_dpd_positive + a.ba_closed_n_dpd_positive)::double precision
           / NULLIF(a.ba_n_active + a.ba_n_closed, 0)                               AS dm_share_contracts_ever_dpd,
       a.ba_closed_n_dpd_positive::double precision / NULLIF(a.ba_n_closed, 0)      AS dm_share_closed_with_dpd,
       (a.ba_pay_active_n_dpd_positive + a.ba_pay_closed_n_dpd_positive)::double precision
           / NULLIF(a.ba_pay_active_n_months + a.ba_pay_closed_n_months, 0)         AS dm_share_pay_months_dpd,
       ap.ap_n_actualdpd_positive::double precision / NULLIF(ap.ap_n_applications, 0) AS dm_share_applications_dpd,
       -- consistency with earlier information
       p.pe_income       / NULLIF(t.tx_amount_median, 0)                            AS dm_income_to_tax_deduction,
       p.pe_income       / NULLIF(ap.ap_last_income, 0)                             AS dm_income_vs_last_application,
       d.credamount_770a / NULLIF(ap.ap_last_credamount, 0)                         AS dm_credit_vs_last_application,
       d.credamount_770a / NULLIF(ap.ap_credamount_max, 0)                          AS dm_credit_vs_largest_previous
FROM features.agg_depth0         AS d
JOIN features.agg_person    AS p  USING (case_id)
JOIN features.agg_applprev  AS ap USING (case_id)
JOIN features.agg_bureau_a  AS a  USING (case_id)
JOIN features.agg_tax       AS t  USING (case_id);

ALTER TABLE features.agg_domain ADD PRIMARY KEY (case_id);