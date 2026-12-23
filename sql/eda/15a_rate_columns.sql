-- Which numeric columns hold an interest rate? Searches the descriptions for the whole
-- word "rate" or for "interest" (same approach as 11a_birth_columns.sql).

SELECT c.table_name::text   AS table_name,
       c.column_name::text  AS column_name,
       d.description
FROM information_schema.columns AS c
JOIN raw.feature_definitions    AS d ON d.variable = c.column_name
WHERE c.table_schema = 'raw'
  AND c.data_type = 'double precision'
  AND (d.description ~* '\mrate\M' OR d.description ~* 'interest')
ORDER BY c.table_name, c.column_name;