-- Depth-0 features: the cleaned static_0 and static_cb_0 rows, one row per case.
-- Reads only the cleaning views and case_id from raw.base (never target, week_num or month).
-- No semicolons inside comments: build_features splits this file on them.

DROP TABLE IF EXISTS features.agg_depth0;

CREATE TABLE features.agg_depth0 AS
SELECT *,
         CASE WHEN cb.case_id IS NOT NULL THEN 1 ELSE 0 END::smallint AS has_static_cb_0
FROM (SELECT case_id FROM raw.base) AS b
LEFT JOIN features.clean_static_0    AS s  USING (case_id)
LEFT JOIN features.clean_static_cb_0 AS cb USING (case_id);

ALTER TABLE features.agg_depth0 ADD PRIMARY KEY (case_id);