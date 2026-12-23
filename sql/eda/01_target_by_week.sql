-- Applications, defaults and default rate per week, with each week's dates.
SELECT week_num,
       MIN(date_decision)               AS first_date,
       MAX(date_decision)               AS last_date,
       COUNT(*)                         AS n_cases,
       SUM(target)                      AS n_defaults,
       AVG(target)::double precision    AS default_rate
FROM raw.base
GROUP BY week_num
ORDER BY week_num;