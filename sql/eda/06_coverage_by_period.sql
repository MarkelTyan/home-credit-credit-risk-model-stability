-- For ONE raw table: % of base cases with at least one record, per period

SELECT CASE WHEN b.week_num <= 38 THEN '0–38'
            WHEN b.week_num <= 58 THEN '39–58'
            WHEN b.week_num <= 64 THEN '59–64'
            WHEN b.week_num <= 70 THEN '65–70'
            WHEN b.week_num <= 78 THEN '71–78'
            ELSE                       '79–91'
       END                                                         AS period,
       MIN(b.week_num)                                             AS first_week,
       COUNT(*)                                                    AS n_cases,
       ROUND(100.0 * AVG(CASE WHEN EXISTS (SELECT 1 FROM {table} AS t
                                           WHERE t.case_id = b.case_id)
                              THEN 1 ELSE 0 END), 1)::double precision AS coverage_pct
FROM raw.base AS b
GROUP BY 1
ORDER BY first_week;