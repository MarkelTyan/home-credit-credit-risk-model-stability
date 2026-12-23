-- Pairs of columns that must be in a logical order (dates) or size (counts).
-- One row per rule: n_pairs = rows where both columns are filled,
-- n_violations = rows breaking the rule. Durations over 50 years are counted separately.

WITH rules AS (
    -- credit_bureau_a_1: contract start before end (active and closed contracts)
              SELECT 'credit_bureau_a_1' AS table_name, 'active start 739d <= active end 289d' AS rule,
                     COUNT(*) FILTER (WHERE dateofcredstart_739d IS NOT NULL AND dateofcredend_289d IS NOT NULL) AS n_pairs,
                     COUNT(*) FILTER (WHERE dateofcredstart_739d > dateofcredend_289d) AS n_violations
              FROM raw.credit_bureau_a_1
    UNION ALL SELECT 'credit_bureau_a_1', 'closed start 181d <= closed end 353d',
                     COUNT(*) FILTER (WHERE dateofcredstart_181d IS NOT NULL AND dateofcredend_353d IS NOT NULL),
                     COUNT(*) FILTER (WHERE dateofcredstart_181d > dateofcredend_353d)
              FROM raw.credit_bureau_a_1
    UNION ALL SELECT 'credit_bureau_a_1', 'closed start 181d <= actual closure 138d',
                     COUNT(*) FILTER (WHERE dateofcredstart_181d IS NOT NULL AND dateofrealrepmt_138d IS NOT NULL),
                     COUNT(*) FILTER (WHERE dateofcredstart_181d > dateofrealrepmt_138d)
              FROM raw.credit_bureau_a_1
    UNION ALL SELECT 'credit_bureau_a_1', 'active contract shorter than 50 years',
                     COUNT(*) FILTER (WHERE dateofcredstart_739d IS NOT NULL AND dateofcredend_289d IS NOT NULL),
                     COUNT(*) FILTER (WHERE dateofcredend_289d - dateofcredstart_739d > 50 * 365.25)
              FROM raw.credit_bureau_a_1
    UNION ALL SELECT 'credit_bureau_a_1', 'closed contract shorter than 50 years',
                     COUNT(*) FILTER (WHERE dateofcredstart_181d IS NOT NULL AND dateofcredend_353d IS NOT NULL),
                     COUNT(*) FILTER (WHERE dateofcredend_353d - dateofcredstart_181d > 50 * 365.25)
              FROM raw.credit_bureau_a_1
    UNION ALL SELECT 'credit_bureau_a_1', 'closed start 181d <= max-overdue-instalments date 148d',
                     COUNT(*) FILTER (WHERE dateofcredstart_181d IS NOT NULL AND numberofoverdueinstlmaxdat_148d IS NOT NULL),
                     COUNT(*) FILTER (WHERE dateofcredstart_181d > numberofoverdueinstlmaxdat_148d)
              FROM raw.credit_bureau_a_1
    UNION ALL SELECT 'credit_bureau_a_1', 'closed start 181d <= max-overdue-amount date 1002d',
                     COUNT(*) FILTER (WHERE dateofcredstart_181d IS NOT NULL AND overdueamountmax2date_1002d IS NOT NULL),
                     COUNT(*) FILTER (WHERE dateofcredstart_181d > overdueamountmax2date_1002d)
              FROM raw.credit_bureau_a_1
    UNION ALL SELECT 'credit_bureau_a_1', 'closed max-overdue-instalments date 148d <= closure 138d',
                     COUNT(*) FILTER (WHERE numberofoverdueinstlmaxdat_148d IS NOT NULL AND dateofrealrepmt_138d IS NOT NULL),
                     COUNT(*) FILTER (WHERE numberofoverdueinstlmaxdat_148d > dateofrealrepmt_138d)
              FROM raw.credit_bureau_a_1
    UNION ALL SELECT 'credit_bureau_a_1', 'active start 739d <= max-overdue-instalments date 641d',
                     COUNT(*) FILTER (WHERE dateofcredstart_739d IS NOT NULL AND numberofoverdueinstlmaxdat_641d IS NOT NULL),
                     COUNT(*) FILTER (WHERE dateofcredstart_739d > numberofoverdueinstlmaxdat_641d)
              FROM raw.credit_bureau_a_1
    UNION ALL SELECT 'credit_bureau_a_1', 'active start 739d <= max-overdue-amount date 1142d',
                     COUNT(*) FILTER (WHERE dateofcredstart_739d IS NOT NULL AND overdueamountmax2date_1142d IS NOT NULL),
                     COUNT(*) FILTER (WHERE dateofcredstart_739d > overdueamountmax2date_1142d)
              FROM raw.credit_bureau_a_1
    UNION ALL SELECT 'credit_bureau_a_1', 'active max overdue instalments 1039l <= instalments 320l',
                     COUNT(*) FILTER (WHERE numberofoverdueinstlmax_1039l IS NOT NULL AND numberofinstls_320l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numberofoverdueinstlmax_1039l > numberofinstls_320l)
              FROM raw.credit_bureau_a_1
    -- credit_bureau_a_1: outstanding instalments cannot exceed instalments
    UNION ALL SELECT 'credit_bureau_a_1', 'active outstanding 59l <= instalments 320l',
                     COUNT(*) FILTER (WHERE numberofoutstandinstls_59l IS NOT NULL AND numberofinstls_320l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numberofoutstandinstls_59l > numberofinstls_320l)
              FROM raw.credit_bureau_a_1
    UNION ALL SELECT 'credit_bureau_a_1', 'closed outstanding 520l <= instalments 229l',
                     COUNT(*) FILTER (WHERE numberofoutstandinstls_520l IS NOT NULL AND numberofinstls_229l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numberofoutstandinstls_520l > numberofinstls_229l)
              FROM raw.credit_bureau_a_1
    -- credit_bureau_b_1: contract date before maturity
    UNION ALL SELECT 'credit_bureau_b_1', 'contract date 551d <= maturity 151d',
                     COUNT(*) FILTER (WHERE contractdate_551d IS NOT NULL AND contractmaturitydate_151d IS NOT NULL),
                     COUNT(*) FILTER (WHERE contractdate_551d > contractmaturitydate_151d)
              FROM raw.credit_bureau_b_1
    -- same client, same birth date in different tables
    UNION ALL SELECT 'static_cb_0', 'birth 337d = applicant birth 259d (person_1)',
                     COUNT(*) FILTER (WHERE s.dateofbirth_337d IS NOT NULL AND p.birth_259d IS NOT NULL),
                     COUNT(*) FILTER (WHERE s.dateofbirth_337d <> p.birth_259d)
              FROM raw.static_cb_0 AS s
              JOIN raw.person_1 AS p ON p.case_id = s.case_id AND p.num_group1 = 0
    UNION ALL SELECT 'static_cb_0', 'birth 574d = applicant birth 259d (person_1)',
                     COUNT(*) FILTER (WHERE s.birthdate_574d IS NOT NULL AND p.birth_259d IS NOT NULL),
                     COUNT(*) FILTER (WHERE s.birthdate_574d <> p.birth_259d)
              FROM raw.static_cb_0 AS s
              JOIN raw.person_1 AS p ON p.case_id = s.case_id AND p.num_group1 = 0
    -- applprev_1: application life cycle and payments
    UNION ALL SELECT 'applprev_1', 'creation 885d <= approval 319d',
                     COUNT(*) FILTER (WHERE creationdate_885d IS NOT NULL AND approvaldate_319d IS NOT NULL),
                     COUNT(*) FILTER (WHERE creationdate_885d > approvaldate_319d)
              FROM raw.applprev_1
    UNION ALL SELECT 'applprev_1', 'approval 319d <= activation 425d',
                     COUNT(*) FILTER (WHERE approvaldate_319d IS NOT NULL AND dateactivated_425d IS NOT NULL),
                     COUNT(*) FILTER (WHERE approvaldate_319d > dateactivated_425d)
              FROM raw.applprev_1
    UNION ALL SELECT 'applprev_1', 'activation 425d <= first instalment 307d',
                     COUNT(*) FILTER (WHERE dateactivated_425d IS NOT NULL AND firstnonzeroinstldate_307d IS NOT NULL),
                     COUNT(*) FILTER (WHERE dateactivated_425d > firstnonzeroinstldate_307d)
              FROM raw.applprev_1
    UNION ALL SELECT 'applprev_1', 'employment start 700d <= creation 885d',
                     COUNT(*) FILTER (WHERE employedfrom_700d IS NOT NULL AND creationdate_885d IS NOT NULL),
                     COUNT(*) FILTER (WHERE employedfrom_700d > creationdate_885d)
              FROM raw.applprev_1
    UNION ALL SELECT 'applprev_1', 'payments made 8l <= instalments 203l',
                     COUNT(*) FILTER (WHERE pmtnum_8l IS NOT NULL AND tenor_203l IS NOT NULL),
                     COUNT(*) FILTER (WHERE pmtnum_8l > tenor_203l)
              FROM raw.applprev_1
    UNION ALL SELECT 'applprev_1', 'applicant aged 14+ at employment start 700d',
                     COUNT(*) FILTER (WHERE a.employedfrom_700d IS NOT NULL AND p.birth_259d IS NOT NULL),
                     COUNT(*) FILTER (WHERE a.employedfrom_700d < p.birth_259d + INTERVAL '14 years')
              FROM raw.applprev_1 AS a
              JOIN raw.person_1 AS p ON p.case_id = a.case_id AND p.num_group1 = 0
    -- person_1 (applicant row): employment starts at 14 or later
    UNION ALL SELECT 'person_1', 'applicant aged 14+ at employment start 271d',
                     COUNT(*) FILTER (WHERE birth_259d IS NOT NULL AND empl_employedfrom_271d IS NOT NULL),
                     COUNT(*) FILTER (WHERE empl_employedfrom_271d < birth_259d + INTERVAL '14 years')
              FROM raw.person_1
              WHERE num_group1 = 0
    -- deposit_1: opening before end
    UNION ALL SELECT 'deposit_1', 'opening 313d <= end 991d',
                     COUNT(*) FILTER (WHERE openingdate_313d IS NOT NULL AND contractenddate_991d IS NOT NULL),
                     COUNT(*) FILTER (WHERE openingdate_313d > contractenddate_991d)
              FROM raw.deposit_1
    -- static_0: instalment counts that look like subsets of each other
    UNION ALL SELECT 'static_0', 'paid 934l <= instalments 657l',
                     COUNT(*) FILTER (WHERE numinstlsallpaid_934l IS NOT NULL AND numinstls_657l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numinstlsallpaid_934l > numinstls_657l)
              FROM raw.static_0
    UNION ALL SELECT 'static_0', 'paid 4499208l <= instalments 657l',
                     COUNT(*) FILTER (WHERE numinstpaid_4499208l IS NOT NULL AND numinstls_657l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numinstpaid_4499208l > numinstls_657l)
              FROM raw.static_0
    UNION ALL SELECT 'static_0', 'paid early 338l <= paid 934l',
                     COUNT(*) FILTER (WHERE numinstpaidearly_338l IS NOT NULL AND numinstlsallpaid_934l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numinstpaidearly_338l > numinstlsallpaid_934l)
              FROM raw.static_0
    UNION ALL SELECT 'static_0', 'overdue 10+ days 728l <= overdue 5+ days 4187116l',
                     COUNT(*) FILTER (WHERE numinstlswithdpd10_728l IS NOT NULL AND numinstlswithdpd5_4187116l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numinstlswithdpd10_728l > numinstlswithdpd5_4187116l)
              FROM raw.static_0
    UNION ALL SELECT 'static_0', 'paid 5+ days early 1087l <= paid 3+ days early 3546850l',
                     COUNT(*) FILTER (WHERE numinstpaidearly5d_1087l IS NOT NULL AND numinstpaidearly3d_3546850l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numinstpaidearly5d_1087l > numinstpaidearly3d_3546850l)
              FROM raw.static_0
    UNION ALL SELECT 'static_0', 'paid 3+ days early 4493216l <= paid early 4493214l',
                     COUNT(*) FILTER (WHERE numinstpaidearly3dest_4493216l IS NOT NULL AND numinstpaidearlyest_4493214l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numinstpaidearly3dest_4493216l > numinstpaidearlyest_4493214l)
              FROM raw.static_0
    UNION ALL SELECT 'static_0', 'paid 5+ days early 4493211l <= paid 3+ days early 4493216l',
                     COUNT(*) FILTER (WHERE numinstpaidearly5dest_4493211l IS NOT NULL AND numinstpaidearly3dest_4493216l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numinstpaidearly5dest_4493211l > numinstpaidearly3dest_4493216l)
              FROM raw.static_0
    UNION ALL SELECT 'static_0', 'paid 2+ days early 4499204l <= paid 4499208l',
                     COUNT(*) FILTER (WHERE numinstmatpaidtearly2d_4499204l IS NOT NULL AND numinstpaid_4499208l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numinstmatpaidtearly2d_4499204l > numinstpaid_4499208l)
              FROM raw.static_0
    UNION ALL SELECT 'static_0', 'paid 5+ days early 4499205l <= paid 2+ days early 4499204l',
                     COUNT(*) FILTER (WHERE numinstpaidearly5dobd_4499205l IS NOT NULL AND numinstmatpaidtearly2d_4499204l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numinstpaidearly5dobd_4499205l > numinstmatpaidtearly2d_4499204l)
              FROM raw.static_0
    UNION ALL SELECT 'static_0', 'unpaid 4493213l <= max unpaid 4493212l',
                     COUNT(*) FILTER (WHERE numinsttopaygrest_4493213l IS NOT NULL AND numinstunpaidmaxest_4493212l IS NOT NULL),
                     COUNT(*) FILTER (WHERE numinsttopaygrest_4493213l > numinstunpaidmaxest_4493212l)
              FROM raw.static_0
)
SELECT table_name,
       rule,
       n_pairs,
       n_violations,
       ROUND(100.0 * n_violations / NULLIF(n_pairs, 0), 3)::double precision AS violation_pct
FROM rules
ORDER BY violation_pct DESC NULLS LAST, table_name, rule;