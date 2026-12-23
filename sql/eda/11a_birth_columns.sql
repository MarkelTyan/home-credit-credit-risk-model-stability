-- Which columns hold a birth date or an age? Searches the column descriptions and names.
--   'birth'  anywhere in the description or the name
--   'age'    as a whole word only (\m = start of a word, \M = end of a word);
--            a plain substring search would also match average, percentage, language, ...

SELECT c.table_name::text   AS table_name,
       c.column_name::text  AS column_name,
       c.data_type::text    AS data_type,
       d.description
FROM information_schema.columns AS c
JOIN raw.feature_definitions    AS d ON d.variable = c.column_name
WHERE c.table_schema = 'raw'
  AND (d.description ~* 'birth'
       OR c.column_name ~* 'birth'
       OR d.description ~* '\mage\M')
ORDER BY c.table_name, c.column_name;