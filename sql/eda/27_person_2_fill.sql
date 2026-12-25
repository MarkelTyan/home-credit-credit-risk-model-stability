-- person_2: which details are filled, on applicant rows (num_group1 = 0) and other persons' rows.
-- Masked text counted as missing.
SELECT num_group1 = 0                                               AS applicant_row,
       COUNT(*)                                                     AS rows,
       COUNT(DISTINCT case_id)                                      AS cases,
       COUNT(empls_employedfrom_796d)                               AS with_employment_start,
       COUNT(NULLIF(empls_employer_name_740m, 'a55475b1'))          AS with_employer_name,
       COUNT(NULLIF(empls_economicalst_849m, 'a55475b1'))           AS with_economic_status,
       COUNT(NULLIF(addres_district_368m, 'a55475b1'))              AS with_address,
       COUNT(NULLIF(conts_role_79m, 'a55475b1'))                    AS with_contact_role,
       COUNT(relatedpersons_role_762t)                              AS with_related_role
FROM raw.person_2
GROUP BY 1
ORDER BY 1 DESC;