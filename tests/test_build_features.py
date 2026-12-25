import pytest

from src.build_features import clean_view_sql
from src.feature_rules import CONTRACT_SETS, DEPENDS_ON, MONTH_DATES, ORDER_RULES

APPLPREV = [("case_id", "integer"), ("num_group1", "smallint"),
            ("creationdate_885d", "date"), ("approvaldate_319d", "date"),
            ("dateactivated_425d", "date"), ("employedfrom_700d", "date"),
            ("firstnonzeroinstldate_307d", "date"), ("pmtnum_8l", "double precision"),
            ("tenor_203l", "double precision"), ("cancelreason_3545846m", "text")]
STATIC = [("case_id", "integer"), ("datefirstoffer_1144d", "date"),
          ("dtlastpmtallstes_4499206d", "date"), ("lastapplicationdate_877d", "date"),
          ("responsedate_1012d", "date"), ("dpdmax_757p", "double precision"),
          ("isbidproduct_1095l", "boolean")]


@pytest.fixture(scope="module")
def applprev():
    return clean_view_sql("applprev_1", APPLPREV)


@pytest.fixture(scope="module")
def static():
    return clean_view_sql("static_0", STATIC)


def test_reads_no_outcome_or_time_columns(applprev, static):
    for sql in (applprev, static):
        assert "target" not in sql and "week_num" not in sql and "month" not in sql


def test_masked_code_to_null(applprev):
    assert "NULLIF(t.cancelreason_3545846m, 'a55475b1')" in applprev


def test_retrieval_and_dropped_columns_left_out(static):
    assert "responsedate_1012d" not in static and "lastapplicationdate_877d" not in static


def test_event_dates_after_decision_null_but_planned_kept(applprev):
    assert "creationdate_885d > date_decision" in applprev
    assert "date_decision - firstnonzeroinstldate_307d AS firstnonzeroinstldate_307d" in applprev


def test_broken_order_nulls_both_values(applprev):
    assert applprev.count("creationdate_885d > approvaldate_319d") == 2


def test_named_rules(static):
    assert "t.dtlastpmtallstes_4499206d IN (DATE '2019-09-16')" in static
    assert "t.dpdmax_757p < 0" in static
    assert "datefirstoffer_1144d IN (DATE '2007-10-29', DATE '2008-04-03')" in static
    assert "AS datefirstoffer_1144d_legacy" in static


def test_missing_rule_column_fails_loudly():
    with pytest.raises(ValueError, match="approvaldate_319d"):
        clean_view_sql("applprev_1", [c for c in APPLPREV if c[0] != "approvaldate_319d"])


def test_record_filter_and_parent_filter(applprev):
    assert "WHERE (creationdate_885d <= date_decision OR creationdate_885d IS NULL)" in applprev
    child = clean_view_sql("applprev_2", [("case_id", "integer"), ("num_group1", "smallint"),
                                          ("num_group2", "smallint"), ("conts_type_509l", "text")])
    assert "FROM features.clean_applprev_1 AS p" in child


def _bureau_a1_columns():
    table = "credit_bureau_a_1"
    names = {c for s in CONTRACT_SETS[table] for c in s["columns"] + s["anchors"]}
    names |= {c for anchor, cols in DEPENDS_ON[table].items() for c in [anchor, *cols]}
    names |= {c for pair in ORDER_RULES[table] for c in pair}
    names |= {c for pair in MONTH_DATES[table].values() for c in pair}
    names -= set(MONTH_DATES[table])                       # built in the view, not raw columns
    kind = lambda n: "date" if n.endswith("d") else "text" if n.endswith("m") else "double precision"
    return [("case_id", "integer"), ("num_group1", "smallint")] + [(n, kind(n)) for n in sorted(names)]


def _final_line(sql: str, col: str) -> str:
    """The stage-3 line for col: the last line that ends with 'AS <col>'."""
    return [l for l in sql.splitlines() if l.rstrip(",").endswith(f"AS {col}")][-1]


def test_bureau_sets_month_dates_and_dependencies():
    sql = clean_view_sql("credit_bureau_a_1", _bureau_a1_columns())
    assert "make_date(t.dpdmaxdateyear_596t::int, t.dpdmaxdatemonth_89t::int, 1) END AS dpdmaxdate_596t" in sql
    assert "AS dpdmaxdateyear_596t" not in sql                 # year/month columns left out
    line = _final_line(sql, "dpdmax_139p")
    assert "dateofcredstart_739d > date_decision" in line       # active contract started after
    assert "dpdmaxdate_596t >= date_trunc('month', date_decision)::date" in line   # worst month not before
    assert "AND dpdmax_139p <> 0)" in line                      # a maximum of 0 is kept
    line = _final_line(sql, "overdueamount_31a")
    assert "dateofrealrepmt_138d > date_decision" in line       # closed after the decision


def test_month_precision_record_date_and_parent():
    sql = clean_view_sql("credit_bureau_b_2", [("case_id", "integer"), ("num_group1", "smallint"),
                                               ("num_group2", "smallint"), ("pmts_date_1107d", "date"),
                                               ("pmts_dpdvalue_108p", "double precision")])
    assert "(pmts_date_1107d < date_trunc('month', date_decision)::date OR pmts_date_1107d IS NULL)" in sql
    assert "FROM features.clean_credit_bureau_b_1 AS p" in sql