-- People on the application (person_1, person_2): one row per case. Row 0 of person_1 is the applicant.
-- Not used: protected characteristics (sex, gender, family and marital status, number of children,
-- language, relationship types, relatives' birth dates), age (already in depth 0),
-- and location values (districts, ZIP codes). Only whether two addresses match is used.
-- person_2 is not used: applicant rows are almost empty (employment details filled once in 1.4M),
-- and employment details exist only for related persons (sql/eda/27_person_2_fill.sql).
-- Employment start in whole years (recorded to the month).
-- Counts of other persons and references: totals only, flagged for the fairness review.
-- No semicolons inside comments: build_features splits this file on them.

DROP TABLE IF EXISTS features.agg_person;

CREATE TABLE features.agg_person AS
WITH applicant AS (
    SELECT case_id,
           education_927m                                       AS pe_education,
           FLOOR(empl_employedfrom_271d / 365.25)::smallint     AS pe_years_employed,
           empl_employedtotal_800l                              AS pe_employed_total,
           empl_industry_691l                                   AS pe_industry,
           housetype_905l                                       AS pe_housetype,
           housingtype_772l                                     AS pe_housingtype,
           incometype_1044t                                     AS pe_incometype,
           mainoccupationinc_384a                               AS pe_income,
           persontype_1072l                                     AS pe_persontype_1072,
           persontype_792l                                      AS pe_persontype_792,
           role_1084l                                           AS pe_contact_role,
           role_993l                                            AS pe_role,
           type_25l                                             AS pe_contact_type,
           safeguarantyflag_411l                                AS pe_safeguaranty,
           remitter_829l                                        AS pe_remitter,
           contaddr_matchlist_1032l                             AS pe_contaddr_in_list,
           contaddr_smempladdr_334l                             AS pe_contaddr_is_employer_addr,
           CASE WHEN registaddr_zipcode_184m IS NOT NULL AND contaddr_zipcode_807m IS NOT NULL
                THEN CASE WHEN registaddr_zipcode_184m = contaddr_zipcode_807m THEN 1 ELSE 0 END
           END::smallint                                        AS pe_registered_eq_contact_zip,
           CASE WHEN registaddr_district_1083m IS NOT NULL AND contaddr_district_15m IS NOT NULL
                THEN CASE WHEN registaddr_district_1083m = contaddr_district_15m THEN 1 ELSE 0 END
           END::smallint                                        AS pe_registered_eq_contact_district
    FROM features.clean_person_1
    WHERE num_group1 = 0
),
persons AS (
    SELECT case_id,
           COUNT(num_group1) FILTER (WHERE num_group1 > 0)      AS pe_n_other_persons,
           COUNT(*) FILTER (WHERE isreference_387l)             AS pe_n_references
    FROM (SELECT case_id FROM raw.base) AS b
    LEFT JOIN features.clean_person_1 USING (case_id)
    GROUP BY case_id
)
SELECT *,
       CASE WHEN a.case_id IS NOT NULL THEN 1 ELSE 0 END::smallint AS has_person
FROM persons
LEFT JOIN applicant AS a USING (case_id);

ALTER TABLE features.agg_person ADD PRIMARY KEY (case_id);