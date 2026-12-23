-- Age at the decision for every birth-date column found by 11a_birth_columns.sql.
-- Applicant ages under 18 or over 100 are impossible.
-- static_cb_0 has one row per case: the client (applicant).
-- person_1: num_group1 = 0 is the applicant, other rows are relatives,
--           so each person_1 column is checked separately for the two kinds of row.
--           For relatives, ages under 18 are valid (children); only over 100 is impossible.

WITH ages AS (
    SELECT 'static_cb_0.dateofbirth_337d' AS birth_column, 'applicant' AS person,
           (b.date_decision - s.dateofbirth_337d) / 365.25 AS age
    FROM raw.static_cb_0 AS s
    JOIN raw.base AS b USING (case_id)
    WHERE s.dateofbirth_337d IS NOT NULL

    UNION ALL
    SELECT 'static_cb_0.dateofbirth_342d', 'applicant',
           (b.date_decision - s.dateofbirth_342d) / 365.25
    FROM raw.static_cb_0 AS s
    JOIN raw.base AS b USING (case_id)
    WHERE s.dateofbirth_342d IS NOT NULL

    UNION ALL
    SELECT 'static_cb_0.birthdate_574d', 'applicant',
           (b.date_decision - s.birthdate_574d) / 365.25
    FROM raw.static_cb_0 AS s
    JOIN raw.base AS b USING (case_id)
    WHERE s.birthdate_574d IS NOT NULL

    UNION ALL
    SELECT 'person_1.birth_259d', 'applicant',
           (b.date_decision - p.birth_259d) / 365.25
    FROM raw.person_1 AS p
    JOIN raw.base AS b USING (case_id)
    WHERE p.num_group1 = 0
      AND p.birth_259d IS NOT NULL

    UNION ALL
    SELECT 'person_1.birth_259d', 'relative',
           (b.date_decision - p.birth_259d) / 365.25
    FROM raw.person_1 AS p
    JOIN raw.base AS b USING (case_id)
    WHERE p.num_group1 > 0
      AND p.birth_259d IS NOT NULL

    UNION ALL
    SELECT 'person_1.birthdate_87d', 'applicant',
           (b.date_decision - p.birthdate_87d) / 365.25
    FROM raw.person_1 AS p
    JOIN raw.base AS b USING (case_id)
    WHERE p.num_group1 = 0
      AND p.birthdate_87d IS NOT NULL

    UNION ALL
    SELECT 'person_1.birthdate_87d', 'relative',
           (b.date_decision - p.birthdate_87d) / 365.25
    FROM raw.person_1 AS p
    JOIN raw.base AS b USING (case_id)
    WHERE p.num_group1 > 0
      AND p.birthdate_87d IS NOT NULL
)
SELECT birth_column,
       person,
       COUNT(*)                                       AS n_values,
       ROUND(MIN(age), 1)::double precision           AS min_age,
       ROUND(MAX(age), 1)::double precision           AS max_age,
       COUNT(*) FILTER (WHERE age < 18)               AS n_under_18,
       COUNT(*) FILTER (WHERE age > 100)              AS n_over_100
FROM ages
GROUP BY birth_column, person
ORDER BY birth_column, person;