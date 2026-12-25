-- Cases present in two tax registries: how many, and (for a and c) are they the same deductions?
-- Same count, same sum and same min/max in nearly all cases = the same data delivered twice.
WITH a AS (SELECT case_id, COUNT(*) AS n, SUM(amount_4527230a) AS s,
                  MIN(amount_4527230a) AS mn, MAX(amount_4527230a) AS mx
           FROM raw.tax_registry_a_1 GROUP BY case_id),
     b AS (SELECT DISTINCT case_id FROM raw.tax_registry_b_1),
     c AS (SELECT case_id, COUNT(*) AS n, SUM(pmtamount_36a) AS s,
                  MIN(pmtamount_36a) AS mn, MAX(pmtamount_36a) AS mx
           FROM raw.tax_registry_c_1 GROUP BY case_id)
SELECT (SELECT COUNT(*) FROM a JOIN c USING (case_id))                                AS cases_a_and_c,
       (SELECT ROUND(100.0 * AVG((a.n = c.n)::int), 1)
          FROM a JOIN c USING (case_id))::double precision                             AS pct_same_count,
       (SELECT ROUND(100.0 * AVG((a.s = c.s)::int), 1)
          FROM a JOIN c USING (case_id))::double precision                             AS pct_same_sum,
       (SELECT ROUND(100.0 * AVG((a.mn = c.mn AND a.mx = c.mx)::int), 1)
          FROM a JOIN c USING (case_id))::double precision                             AS pct_same_min_max,
       (SELECT COUNT(*) FROM a JOIN b USING (case_id))                                AS cases_a_and_b,
       (SELECT COUNT(*) FROM b JOIN c USING (case_id))                                AS cases_b_and_c;