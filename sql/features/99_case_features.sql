-- features.case_features: the one table training, the holdout check, batch scoring and the API read.
-- One row per case (holdout included), built from base (case_id only) and the accepted groups,
-- joined in the same order as the 03_features experiments (so columns line up with p3_domain_avg3).
-- Not included (no measurable gain, tables kept for next step): agg_bureau_b, agg_accounts.
-- No target, week_num or month: they are joined from raw.base only when training or evaluating.
-- No semicolons inside comments: build_features splits this file on them.

DROP TABLE IF EXISTS features.case_features;

CREATE TABLE features.case_features AS
SELECT *
FROM (SELECT case_id FROM raw.base) AS b
JOIN features.agg_depth0   USING (case_id)
JOIN features.agg_applprev USING (case_id)
JOIN features.agg_bureau_a USING (case_id)
JOIN features.agg_person   USING (case_id)
JOIN features.agg_tax      USING (case_id)
JOIN features.agg_domain   USING (case_id);

ALTER TABLE features.case_features ADD PRIMARY KEY (case_id);