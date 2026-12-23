-- Range of ONE interest-rate column, with counts of negative values (impossible) and of
-- values above 100 (shown for information: units differ between columns, and yearly rates
-- of short-term loans can legitimately exceed 100%).

SELECT COUNT({column})                                                 AS n_values,
       MIN({column})                                                   AS min_value,
       percentile_disc(0.5)  WITHIN GROUP (ORDER BY {column})          AS p50,
       percentile_disc(0.99) WITHIN GROUP (ORDER BY {column})          AS p99,
       MAX({column})                                                   AS max_value,
       COUNT(*) FILTER (WHERE {column} < 0)                            AS n_negative,
       COUNT(*) FILTER (WHERE {column} > 100)                          AS n_over_100
FROM {table};