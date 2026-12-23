-- Is num_group1 = 0 the applicant? How often key columns are filled?
-- in row 0 versus the other rows of raw.person_1.
-- COUNT(column) counts only non-NULL values, so COUNT(column) / COUNT(*) = share filled.

SELECT (num_group1 = 0)                                                    AS is_row_0,
       COUNT(*)                                                            AS n_rows,
       COUNT(DISTINCT case_id)                                             AS n_cases,
       (COUNT(birth_259d)                 / COUNT(*)::double precision)    AS share_birth_date,
       (COUNT(mainoccupationinc_384a)     / COUNT(*)::double precision)    AS share_income,
       (COUNT(incometype_1044t)           / COUNT(*)::double precision)    AS share_income_type,
       (COUNT(sex_738l)                   / COUNT(*)::double precision)    AS share_sex,
       (COUNT(relationshiptoclient_415t)  / COUNT(*)::double precision)    AS share_relationship
FROM raw.person_1
GROUP BY (num_group1 = 0)
ORDER BY is_row_0 DESC;