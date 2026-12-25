"""Build the features schema from the raw tables.

Layer 1 (this module): one cleaning VIEW per raw table, features.clean_<table>, generated
from information_schema + the rules in src/feature_rules.py. The generated SQL is
also written to sql/features/clean/<table>.sql so it can be read and reviewed in Git.
Layers 2-3 (later steps): sql/features/NN_<group>.sql aggregate the clean views.

The views read only date_decision from raw.base (never target, week_num or month) and
cover every case, holdout included.

Usage:
    docker compose run --rm pipeline python -m src.build_features --all
"""
import argparse
import re
import time
from pathlib import Path

from src.db import execute, read_sql
from src.feature_rules import (APPLICANT_BIRTH_DATES, CENSORED, DROP_COLUMNS, MAX_AGE, MIN_AGE,
                               MISSING_CODE, NOT_NEGATIVE, NULL_VALUES, ORDER_RULES,
                               PLACEHOLDER_DATE_BEFORE, PLACEHOLDER_DATES, PLANNED_DATES,
                               RECORD_DATE, RETRIEVAL_DATE, CONTRACT_SETS, DEPENDS_ON, MONTH_DATES, 
                               KEEP_ZERO_MAXIMA, MONTH_PRECISION_DATES)

ROOT = Path(__file__).resolve().parents[1]
CLEAN_SQL_DIR = ROOT / "sql/features/clean"
KEYS = ("case_id", "num_group1", "num_group2")
NAME = re.compile(r"^[a-z][a-z0-9_]*$")   # names are pasted into SQL: allow plain names only
SEP = ",\n           "
FEATURE_SQL_DIR = ROOT / "sql/features"


def _literal(value, dtype: str) -> str:
    if dtype == "date":
        return f"DATE '{value}'"
    if dtype == "text":
        return f"'{value}'"
    return str(value)


def _null_when(expr: str, conditions: list[str]) -> str:
    """expr, or NULL when any condition holds."""
    if not conditions:
        return expr
    return f"CASE WHEN {' OR '.join(conditions)} THEN NULL ELSE {expr} END"


def _value_expr(col: str, dtype: str) -> str:
    """Stage 1: placeholder, masked and impossible values -> NULL (raw values, t = raw table)."""
    x = f"t.{col}"
    expr = f"NULLIF({x}, '{MISSING_CODE}')" if dtype == "text" else x
    conditions = []
    if dtype == "date":
        conditions.append(f"{x} < DATE '{PLACEHOLDER_DATE_BEFORE}'")
        conditions += [f"{x} = DATE '{d}'" for d in PLACEHOLDER_DATES]
        if col in APPLICANT_BIRTH_DATES:
            conditions.append(f"{x} > b.date_decision - INTERVAL '{MIN_AGE} years'")
            conditions.append(f"{x} < b.date_decision - INTERVAL '{MAX_AGE} years'")
    if col in NOT_NEGATIVE:
        conditions.append(f"{x} < 0")
    if col in NULL_VALUES:
        conditions.append(f"{x} IN ({', '.join(_literal(v, dtype) for v in NULL_VALUES[col])})")
    return _null_when(expr, conditions)


def _censored_condition(col: str, rule: dict) -> str:
    if "dates" in rule:
        return f"{col} IN ({', '.join(_literal(d, 'date') for d in rule['dates'])})"
    return f"{col} <= DATE '{rule['on_or_before']}'"


def _month_date_expr(year: str, month: str) -> str:
    """First day of the month; NULL for impossible years or months (no error from make_date)."""
    y, m = f"t.{year}", f"t.{month}"
    return (f"CASE WHEN {y} BETWEEN 1901 AND 2100 AND {m} BETWEEN 1 AND 12 "
            f"THEN make_date({y}::int, {m}::int, 1) END")


def _after(col: str, month_dates) -> str:
    """Condition: the date in col is after the decision. A month date counts from the decision's month."""
    if col in month_dates:
        return f"{col} >= date_trunc('month', date_decision)::date"
    return f"{col} > date_decision"


def _final_exprs(col: str, dtype: str, month_dates=frozenset(),
                 set_anchors=(), date_anchors=()) -> list[str]:
    """Stage 3: dates -> days before the decision (timing rule, censoring).
    set_anchors: contract dates; when after the decision, the column -> NULL.
    date_anchors: the date of this value; when after the decision, the value -> NULL
    (except a maximum of 0, see KEEP_ZERO_MAXIMA)."""
    after_anchor = [_after(a, month_dates) for a in set_anchors if a != col]
    for a in date_anchors:
        condition = _after(a, month_dates)
        after_anchor.append(f"({condition} AND {col} <> 0)" if col in KEEP_ZERO_MAXIMA else condition)
    if dtype != "date":
        return [f"{_null_when(col, after_anchor)} AS {col}"] if after_anchor else [col]
    conditions = ([] if col in PLANNED_DATES else [_after(col, month_dates)]) + after_anchor
    exprs = []
    rule = CENSORED.get(col)
    if rule:
        censored = _censored_condition(col, rule)
        conditions.append(censored)
        exprs.append(f"CASE WHEN {col} IS NULL OR {col} > date_decision THEN NULL "
                     f"WHEN {censored} THEN 1 ELSE 0 END::smallint AS {col}_{rule['flag']}")
    return [f"{_null_when(f'date_decision - {col}', conditions)} AS {col}"] + exprs


def _statements(path: Path) -> list[str]:
    """SQL statements of a file, split on ';' (comment-only pieces skipped)."""
    pieces = path.read_text(encoding="utf-8").split(";")
    return [p for p in pieces if re.sub(r"--[^\n]*", "", p).strip()]


def all_raw_tables() -> list[str]:
    """Every raw table keyed by case_id, except base."""
    meta = raw_columns()
    keyed = meta.groupby("table_name")["column_name"].agg(lambda s: "case_id" in set(s))
    return sorted(t for t, ok in keyed.items() if ok and t != "base")


def all_groups() -> list[str]:
    """Every sql/features/NN_<group>.sql, in file order (00 ... 99)."""
    return [p.stem.split("_", 1)[1] for p in sorted(FEATURE_SQL_DIR.glob("[0-9][0-9]_*.sql"))]


def build_groups(groups: list[str]) -> None:
    """Run sql/features/NN_<group>.sql for each group; each creates features.agg_<group>."""
    files = {p.stem.split("_", 1)[1]: p for p in sorted(FEATURE_SQL_DIR.glob("[0-9][0-9]_*.sql"))}
    for group in groups:
        if group not in files:
            raise ValueError(f"No sql/features/NN_{group}.sql; found groups: {sorted(files)}")
        started = time.time()
        for statement in _statements(files[group]):
            execute(statement)
        table = "case_features" if group == "case_features" else f"agg_{group}"
        n = read_sql(f"SELECT COUNT(*) AS n FROM features.{table}").iloc[0, 0]
        print(f"features.{table}: {n:,} rows, {time.time() - started:.0f}s", flush=True)


def clean_view_sql(table: str, columns: list[tuple[str, str]]) -> str:
    """CREATE VIEW statement for features.clean_<table>.

    columns: (column_name, data_type) pairs of raw.<table>, in table order.
    """
    dtypes = dict(columns)
    bad = [c for c in [table, *dtypes] if not NAME.match(c)]
    if bad:
        raise ValueError(f"Unexpected names: {bad}")
    derived = MONTH_DATES.get(table, {})
    parts = {c for pair in derived.values() for c in pair}
    set_anchors: dict[str, list[str]] = {}
    for s in CONTRACT_SETS.get(table, []):
        for c in s["columns"]:
            set_anchors.setdefault(c, []).extend(s["anchors"])
    date_anchors: dict[str, list[str]] = {}
    for anchor, dependents in DEPENDS_ON.get(table, {}).items():
        for c in dependents:
            date_anchors.setdefault(c, []).append(anchor)
    needed = {c for pair in ORDER_RULES.get(table, []) for c in pair} | parts \
             | set(set_anchors) | set(date_anchors) \
             | {a for anchors in [*set_anchors.values(), *date_anchors.values()] for a in anchors}
    if table in RECORD_DATE:
        needed.add(RECORD_DATE[table])
    if missing := needed - set(dtypes) - set(derived):
        raise ValueError(f"Rules for {table} name columns it does not have: {sorted(missing)}")

    keys = [c for c in KEYS if c in dtypes]
    cols = [c for c in dtypes if c not in KEYS and c not in DROP_COLUMNS and c not in parts
            and not RETRIEVAL_DATE.match(c)] + list(derived)
    dtypes.update({d: "date" for d in derived})
    month_dates = set(derived) | (MONTH_PRECISION_DATES & set(dtypes))

    broken: dict[str, list[str]] = {}
    for a, b in ORDER_RULES.get(table, []):
        broken.setdefault(a, []).append(f"{a} > {b}")
        broken.setdefault(b, []).append(f"{a} > {b}")

    values = [f"t.{k}" for k in keys] + ["b.date_decision"] + [f"{_month_date_expr(*derived[c])} AS {c}" 
            if c in derived else f"{_value_expr(c, dtypes[c])} AS {c}" for c in cols]
    ordered = keys + ["date_decision"] + \
              [f"{_null_when(c, broken[c])} AS {c}" if c in broken else c for c in cols]
    final = keys + [e for c in cols for e in _final_exprs(c, dtypes[c], month_dates, 
            set_anchors.get(c, ()), date_anchors.get(c, ()))]
    conditions = []
    if record := RECORD_DATE.get(table):
        keep = (f"{record} < date_trunc('month', date_decision)::date" if record in month_dates
                else f"{record} <= date_decision")
        conditions.append(f"({keep} OR {record} IS NULL)")
    parent = re.sub(r"_2$", "_1", table)
    if "num_group2" in dtypes and parent in RECORD_DATE:
        conditions.append(f"EXISTS (SELECT 1 FROM features.clean_{parent} AS p\n"
                          f"              WHERE p.case_id = o.case_id AND p.num_group1 = o.num_group1)")
    where = ("\nWHERE " + "\n  AND ".join(conditions)) if conditions else ""

    return (
        "-- Generated by src/build_features.py from information_schema and src/feature_rules.py.\n"
        "-- Do not edit by hand: change the rules and rebuild.\n"
        f"CREATE VIEW features.clean_{table} AS\n"
        "WITH v AS (    -- stage 1: placeholder, masked and impossible values -> NULL\n"
        f"    SELECT {SEP.join(values)}\n"
        f"    FROM raw.{table} AS t\n"
        "    JOIN raw.base AS b USING (case_id)\n"
        "), o AS (      -- stage 2: broken logical order -> both values NULL\n"
        f"    SELECT {SEP.join(ordered)}\n"
        "    FROM v\n"
        ")\n"
        "-- stage 3: dates -> days before the decision (after the decision -> NULL unless planned)\n"
        f"SELECT {SEP.join(final)}\n"
        f"FROM o{where}\n"
    )


def unknown_rule_columns(all_columns: set[str]) -> set[str]:
    """Columns named in the global rules that exist in no raw table (typos)."""
    named = (DROP_COLUMNS | PLANNED_DATES | NOT_NEGATIVE | APPLICANT_BIRTH_DATES
             | set(NULL_VALUES) | set(CENSORED) | set(RECORD_DATE.values()))
    return named - all_columns


def raw_columns():
    return read_sql("""
        SELECT table_name, column_name, data_type
        FROM information_schema.columns
        WHERE table_schema = 'raw'
        ORDER BY table_name, ordinal_position
    """)


def build_clean_views(tables: list[str]) -> None:
    meta = raw_columns()
    if unknown := unknown_rule_columns(set(meta["column_name"])):
        raise ValueError(f"Rules name columns that exist in no raw table: {sorted(unknown)}")
    existing = set(meta["table_name"])
    chosen = list(tables)
    for t in tables:                                   # a parent's child view depends on it: rebuild both
        child = re.sub(r"_1$", "_2", t)
        if child != t and child in existing and child not in chosen:
            chosen.append(child)
    chosen.sort(key=lambda t: t.endswith("_2"))        # parents before children
    CLEAN_SQL_DIR.mkdir(parents=True, exist_ok=True)
    for table in chosen:
        rows = meta[meta["table_name"] == table]
        if rows.empty:
            raise ValueError(f"raw.{table} not found")
        sql = clean_view_sql(table, list(zip(rows["column_name"], rows["data_type"])))
        (CLEAN_SQL_DIR / f"{table}.sql").write_text(sql, encoding="utf-8")
        execute(f"DROP VIEW IF EXISTS features.clean_{table} CASCADE")
        execute(sql)
        print(f"features.clean_{table}: {len(rows)} raw columns", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--clean", nargs="+", metavar="TABLE", help="build cleaning views for these raw tables")
    parser.add_argument("--groups", nargs="+", metavar="GROUP", help="build features.agg_<group> from sql/features/NN_<group>.sql")
    parser.add_argument("--all", action="store_true",
                        help="rebuild every cleaning view, every group and features.case_features")
    args = parser.parse_args()
    if args.all:
        build_clean_views(all_raw_tables())
        build_groups(all_groups())
        return
    if args.clean:
        build_clean_views(args.clean)
    if args.groups:
        build_groups(args.groups)


if __name__ == "__main__":
    main()