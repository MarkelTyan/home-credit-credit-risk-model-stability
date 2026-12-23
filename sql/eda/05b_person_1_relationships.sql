-- Who are the other people (num_group1 > 0) in raw.person_1?

SELECT relationshiptoclient_415t AS relationship,
       COUNT(*)                  AS n_rows
FROM raw.person_1
WHERE num_group1 > 0
GROUP BY relationshiptoclient_415t
ORDER BY n_rows DESC;