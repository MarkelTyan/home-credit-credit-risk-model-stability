"""Data rules, as data (decisions and evidence in docs/data_quality.md).

src/build_features.py turns these rules into the cleaning views features.clean_<table>.
It checks that every column named here exists in the raw tables, so a typo fails
loudly instead of silently doing nothing.
"""
import re

# ------------------------------------------------------------ every column of a kind
MISSING_CODE = "a55475b1"                 # hidden "missing" code (53 masked columns) -> NULL in every text column
PLACEHOLDER_DATE_BEFORE = "1901-01-01"    # 1900-01-01 / 1900-01-15 -> NULL in every date column
PLACEHOLDER_DATES = ["2098-01-15"]        # -> NULL in every date column

# When the data was obtained, not when something happened: never a feature (left out)
RETRIEVAL_DATE = re.compile(r"^(responsedate|assignmentdate|recorddate|refreshdate|lastupdate)_")

# Future by design: kept as negative "days until". Every other date after the decision -> NULL.
PLANNED_DATES = {
    "dateofcredend_289d", "dateofcredend_353d",          # credit_bureau_a_1: planned end (active / closed)
    "contractmaturitydate_151d",                         # credit_bureau_b_1
    "firstnonzeroinstldate_307d",                        # applprev_1
    "contractenddate_991d",                              # deposit_1
}

# ------------------------------------------------------------ named columns
DROP_COLUMNS = {
    "lastrepayingdate_696d", "validfrom_1069d",          # mostly dated after the decision
    "lastapplicationdate_877d", "lastapprdate_640d",     # provider summaries of applprev_1: rebuild later
    "description_351m", "interestrate_508l",             # mostly empty
    # static_cb_0 tax summaries split by provider (c / a / b), no timing filter: replaced by agg_tax
    "pmtaverage_3a", "pmtaverage_4527227a", "pmtaverage_4955615a",
    "pmtcount_693l", "pmtcount_4527229l", "pmtcount_4955617l",
}

NULL_VALUES = {                                          # specific placeholder values -> NULL
    "dtlastpmtallstes_4499206d": ["2019-09-16"],         # system date
}

NOT_NEGATIVE = {                                         # impossible negatives -> NULL
    "dpdmax_757p", "pmts_dpd_303p",                      # days past due
    "interesteffectiverate_369l",                        # interest rate
    "amount_416a",                                       # deposit amount
}

APPLICANT_BIRTH_DATES = {"dateofbirth_337d", "dateofbirth_342d"}   # age outside MIN_AGE..MAX_AGE -> NULL
MIN_AGE, MAX_AGE = 18, 100

CENSORED = {   # date stands for "on or before": flag column <name>_<flag>; days set to NULL when flagged
    "datefirstoffer_1144d": {"flag": "legacy", "dates": ["2007-10-29", "2008-04-03"]},
    "firstclxcampaign_1125d": {"flag": "censored", "on_or_before": "2016-01-31"},
}

# (a, b) must satisfy a <= b; when broken, both values -> NULL (sql/eda/21_order_checks.sql).
# Not listed on purpose: activation vs first instalment (applprev_1) and worst-overdue date vs
# closure (credit_bureau_a_1) are too common to be errors, and static_0 counts follow no rule.
ORDER_RULES = {
    "credit_bureau_a_1": [
        ("dateofcredstart_739d", "dateofcredend_289d"),            # active: start <= planned end
        ("dateofcredstart_739d", "numberofoverdueinstlmaxdat_641d"),
        ("dateofcredstart_739d", "overdueamountmax2date_1142d"),
        ("dateofcredstart_181d", "dateofcredend_353d"),            # closed: start <= planned end
        ("dateofcredstart_181d", "dateofrealrepmt_138d"),          # closed: start <= actual closure
        ("dateofcredstart_181d", "numberofoverdueinstlmaxdat_148d"),
        ("dateofcredstart_181d", "overdueamountmax2date_1002d"),
        ("numberofoutstandinstls_59l", "numberofinstls_320l"),     # active: outstanding <= instalments
        ("numberofoutstandinstls_520l", "numberofinstls_229l"),    # closed: outstanding <= instalments
    ],
    "credit_bureau_b_1": [("contractdate_551d", "contractmaturitydate_151d")],
    "applprev_1": [
        ("creationdate_885d", "approvaldate_319d"),
        ("approvaldate_319d", "dateactivated_425d"),
        ("employedfrom_700d", "creationdate_885d"),
        ("pmtnum_8l", "tenor_203l"),
    ],
    "deposit_1": [("openingdate_313d", "contractenddate_991d")],
}

# Depth-1/2 tables: the column that dates each record; records after the decision are dropped.
# Filled in group by group, after checking each table's dates.
RECORD_DATE: dict[str, str] = {
    "applprev_1": "creationdate_885d",   # 22_applprev_record_dates.sql: 65 missing, none with later dates
    "credit_bureau_b_1": "contractdate_551d",   # 26_bureau_b_dates.sql: one contract per row, 0.85% after
    "credit_bureau_b_2": "pmts_date_1107d",     # payment month (month precision, see below)
    "tax_registry_b_1": "deductiondate_4917603d",   # 29_tax_dates.sql: 7.9% after the decision
    "tax_registry_c_1": "processingdate_168d",      # 21.7% after (processing lags the deduction)
    "debitcard_1": "openingdate_857d",     # card opened after the decision -> dropped
    "deposit_1": "openingdate_313d",       # deposit opened after the decision -> dropped
}

# Dates stored on a fixed day that stand for a whole month: timing is month-precise.
MONTH_PRECISION_DATES = {"pmts_date_1107d"}     # always the 15th (26_bureau_b_dates.sql)

# ------------------------------------------------------------ credit bureau a 
# Month-precision dates built from a year column and a month column (sql/eda layout checks).
# The year and month columns themselves are left out of the view.
MONTH_DATES = {
    "credit_bureau_a_1": {
        "dpdmaxdate_596t": ("dpdmaxdateyear_596t", "dpdmaxdatemonth_89t"),                     # active: worst DPD
        "overdueamountmaxdate_2t": ("overdueamountmaxdateyear_2t", "overdueamountmaxdatemonth_365t"),   # active
        "dpdmaxdate_896t": ("dpdmaxdateyear_896t", "dpdmaxdatemonth_442t"),                     # closed: worst DPD
        "overdueamountmaxdate_994t": ("overdueamountmaxdateyear_994t", "overdueamountmaxdatemonth_284t"),  # closed
    },
    "credit_bureau_a_2": {
        "pmtsdate_1139t": ("pmts_year_1139t", "pmts_month_158t"),                               # active payment month
        "pmtsdate_507t": ("pmts_year_507t", "pmts_month_706t"),                                 # closed payment month
    },
    "credit_bureau_b_1": {
        "dpdmaxdate_742t": ("dpdmaxdateyear_742t", "dpdmaxdatemonth_804t"),
        "overdueamountmaxdate_432t": ("overdueamountmaxdateyear_432t", "overdueamountmaxdatemonth_494t"),
    },
}

# Columns of each contract set (filled only with that kind of contract).
_BUREAU_A_ACTIVE = [
    "dateofcredstart_739d", "dateofcredend_289d", "dpdmax_139p", "dpdmaxdate_596t",
    "overdueamount_659a", "overdueamountmax_155a", "overdueamountmaxdate_2t",
    "overdueamountmax2_14a", "overdueamountmax2date_1142d",
    "numberofoverdueinstls_725l", "numberofoverdueinstlmax_1039l", "numberofoverdueinstlmaxdat_641d",
    "monthlyinstlamount_332a", "instlamount_768a", "numberofinstls_320l", "numberofoutstandinstls_59l",
    "outstandingamount_362a", "totalamount_996a", "residualamount_856a", "credlmt_935a",
    "periodicityofpmts_837l", "nominalrate_281l", "annualeffectiverate_63l", "contractsum_5085717l",
    "prolongationcount_599l", "classificationofcontr_13m", "contractst_545m",
    "financialinstitution_591m", "purposeofcred_426m",
    # client-level summaries that appear with an active contract
    "numberofcontrsvalue_258l", "totaldebtoverduevalue_178a", "totaloutstanddebtvalue_39a", "subjectrole_182m",
    "numberofcontrsvalue_358l", "totaldebtoverduevalue_718a", "totaloutstanddebtvalue_668a", "subjectrole_93m",
    "debtoutstand_525a", "debtoverdue_47a",
]
_BUREAU_A_CLOSED = [
    "dateofcredstart_181d", "dateofcredend_353d", "dateofrealrepmt_138d", "dpdmax_757p", "dpdmaxdate_896t",
    "overdueamount_31a", "overdueamountmax_35a", "overdueamountmaxdate_994t",
    "overdueamountmax2_398a", "overdueamountmax2date_1002d",
    "numberofoverdueinstls_834l", "numberofoverdueinstlmax_1151l", "numberofoverdueinstlmaxdat_148d",
    "monthlyinstlamount_674a", "instlamount_852a", "numberofinstls_229l", "numberofoutstandinstls_520l",
    "outstandingamount_354a", "totalamount_6a", "residualamount_488a", "credlmt_230a",
    "periodicityofpmts_1102l", "nominalrate_498l", "annualeffectiverate_199l", "prolongationcount_1120l",
    "classificationofcontr_400m", "contractst_964m", "financialinstitution_382m", "purposeofcred_874m",
]

# A set's columns -> NULL when any of its anchor dates is after the decision.
CONTRACT_SETS = {
    "credit_bureau_a_1": [
        {"anchors": ["dateofcredstart_739d"], "columns": _BUREAU_A_ACTIVE},
        # closed after the decision = still active at the decision: the whole closed contract is left out
        {"anchors": ["dateofcredstart_181d", "dateofrealrepmt_138d"], "columns": _BUREAU_A_CLOSED},
    ],
    "credit_bureau_a_2": [
        {"anchors": ["pmtsdate_1139t"], "columns": ["pmts_dpd_1073p", "pmts_overdue_1140a",
                                                    "collater_valueofguarantee_1124l", "collater_typofvalofguarant_298m",
                                                    "collaterals_typeofguarante_669m", "subjectroles_name_838m"]},
        {"anchors": ["pmtsdate_507t"], "columns": ["pmts_dpd_303p", "pmts_overdue_1152a",
                                                   "collater_valueofguarantee_876l", "collater_typofvalofguarant_407m",
                                                   "collaterals_typeofguarante_359m", "subjectroles_name_541m"]},
    ],
}

# Value -> NULL when the date of that value is after the decision (worst arrears and their dates).
DEPENDS_ON = {
    "credit_bureau_a_1": {
        "dpdmaxdate_596t": ["dpdmax_139p"],
        "overdueamountmaxdate_2t": ["overdueamountmax_155a"],
        "overdueamountmax2date_1142d": ["overdueamountmax2_14a"],
        "numberofoverdueinstlmaxdat_641d": ["numberofoverdueinstlmax_1039l"],
        "dpdmaxdate_896t": ["dpdmax_757p"],
        "overdueamountmaxdate_994t": ["overdueamountmax_35a"],
        "overdueamountmax2date_1002d": ["overdueamountmax2_398a"],
        "numberofoverdueinstlmaxdat_148d": ["numberofoverdueinstlmax_1151l"],
    },
    "credit_bureau_b_1": {
        "dpdmaxdate_742t": ["dpdmax_851p"],
        "overdueamountmaxdate_432t": ["overdueamountmax_950a"],
    },
}

# Worst-arrears maxima: when their date is after the decision, a maximum of 0 stays
# (0 over a longer window implies 0 before the decision). Only non-zero maxima -> NULL.
# Evidence: sql/eda/24a_worst_dpd_month.sql (non-zero maxima ~2x as common in and after the decision month).
KEEP_ZERO_MAXIMA = {
    "dpdmax_139p", "overdueamountmax_155a", "overdueamountmax2_14a", "numberofoverdueinstlmax_1039l",   # active
    "dpdmax_757p", "overdueamountmax_35a", "overdueamountmax2_398a", "numberofoverdueinstlmax_1151l",   # closed
    "dpdmax_851p", "overdueamountmax_950a"
}
