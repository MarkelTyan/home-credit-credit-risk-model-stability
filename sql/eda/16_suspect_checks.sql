-- Exact counts for each suspected data-quality problem found in the profiles
-- (07_column_profile, 09_numeric_profile, 10_date_profile, 12_top_values,
-- 13_date_counts, 14_day_of_month).
-- One row per check: the evidence behind each entry in docs/data_quality.md.
-- n_flagged = rows with the problem, n_values = non-missing rows in that column.
-- Not here: impossible ages (11b_age_check.sql) and negative interest rates (15b_rate_check.sql).

-- Placeholder dates: 1900
          SELECT 'credit_bureau_a_1' AS table_name, 'dateofcredend_353d' AS column_name,
                 'date in 1900' AS issue,
                 COUNT(*) FILTER (WHERE dateofcredend_353d < DATE '1901-01-01') AS n_flagged,
                 COUNT(dateofcredend_353d) AS n_values
          FROM raw.credit_bureau_a_1
UNION ALL SELECT 'credit_bureau_a_1', 'dateofrealrepmt_138d', 'date in 1900',
                 COUNT(*) FILTER (WHERE dateofrealrepmt_138d < DATE '1901-01-01'), COUNT(dateofrealrepmt_138d)
          FROM raw.credit_bureau_a_1
UNION ALL SELECT 'static_cb_0', 'dateofbirth_337d', 'date in 1900',
                 COUNT(*) FILTER (WHERE dateofbirth_337d < DATE '1901-01-01'), COUNT(dateofbirth_337d)
          FROM raw.static_cb_0

-- Placeholder dates: 2098-01-15
UNION ALL SELECT 'credit_bureau_a_1', 'dateofcredend_353d', 'date 2098-01-15',
                 COUNT(*) FILTER (WHERE dateofcredend_353d = DATE '2098-01-15'), COUNT(dateofcredend_353d)
          FROM raw.credit_bureau_a_1
UNION ALL SELECT 'credit_bureau_a_1', 'dateofcredend_289d', 'date 2098-01-15',
                 COUNT(*) FILTER (WHERE dateofcredend_289d = DATE '2098-01-15'), COUNT(dateofcredend_289d)
          FROM raw.credit_bureau_a_1
UNION ALL SELECT 'credit_bureau_a_1', 'dateofrealrepmt_138d', 'date 2098-01-15',
                 COUNT(*) FILTER (WHERE dateofrealrepmt_138d = DATE '2098-01-15'), COUNT(dateofrealrepmt_138d)
          FROM raw.credit_bureau_a_1

-- Placeholder years: 1900
UNION ALL SELECT 'credit_bureau_b_1', 'dpdmaxdateyear_742t', 'year 1900',
                 COUNT(*) FILTER (WHERE dpdmaxdateyear_742t = 1900), COUNT(dpdmaxdateyear_742t)
          FROM raw.credit_bureau_b_1
UNION ALL SELECT 'credit_bureau_b_1', 'overdueamountmaxdateyear_432t', 'year 1900',
                 COUNT(*) FILTER (WHERE overdueamountmaxdateyear_432t = 1900), COUNT(overdueamountmaxdateyear_432t)
          FROM raw.credit_bureau_b_1

-- Dates that dominate their column
UNION ALL SELECT 'static_0', 'datefirstoffer_1144d', 'first dates 2007-10-29 / 2008-04-03',
                 COUNT(*) FILTER (WHERE datefirstoffer_1144d IN (DATE '2007-10-29', DATE '2008-04-03')),
                 COUNT(datefirstoffer_1144d)
          FROM raw.static_0
UNION ALL SELECT 'static_0', 'firstclxcampaign_1125d', 'earliest date 2016-01-31',
                 COUNT(*) FILTER (WHERE firstclxcampaign_1125d = DATE '2016-01-31'), COUNT(firstclxcampaign_1125d)
          FROM raw.static_0
UNION ALL SELECT 'static_0', 'dtlastpmtallstes_4499206d', 'single date 2019-09-16',
                 COUNT(*) FILTER (WHERE dtlastpmtallstes_4499206d = DATE '2019-09-16'), COUNT(dtlastpmtallstes_4499206d)
          FROM raw.static_0


-- Impossible values
UNION ALL SELECT 'credit_bureau_a_1', 'dpdmax_757p', 'negative days past due',
                 COUNT(*) FILTER (WHERE dpdmax_757p < 0), COUNT(dpdmax_757p)
          FROM raw.credit_bureau_a_1
UNION ALL SELECT 'credit_bureau_a_2', 'pmts_dpd_303p', 'negative days past due',
                 COUNT(*) FILTER (WHERE pmts_dpd_303p < 0), COUNT(pmts_dpd_303p)
          FROM raw.credit_bureau_a_2
UNION ALL SELECT 'deposit_1', 'amount_416a', 'negative deposit amount',
                 COUNT(*) FILTER (WHERE amount_416a < 0), COUNT(amount_416a)
          FROM raw.deposit_1

ORDER BY table_name, column_name, issue;