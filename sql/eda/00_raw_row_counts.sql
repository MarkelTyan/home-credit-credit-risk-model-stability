-- Exact row count and disk size of every table in the raw schema.
SELECT t.table_name,
       (xpath('/row/n/text()',
              query_to_xml(format('SELECT COUNT(*) AS n FROM raw.%I', t.table_name),
                           false, true, '')))[1]::text::bigint AS row_count,
       pg_size_pretty(pg_total_relation_size(format('raw.%I', t.table_name))) AS size_on_disk
FROM information_schema.tables AS t
WHERE t.table_schema = 'raw'
ORDER BY t.table_name;

-- Total size of the whole database
SELECT pg_size_pretty(pg_database_size(current_database())) AS database_size;