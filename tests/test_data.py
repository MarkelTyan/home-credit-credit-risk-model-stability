"""Data checks on the database. Skipped when the database or the Parquet files are unavailable."""
import re

import pyarrow.parquet as pq
import pytest
import json

from pathlib import Path
from src.db import read_sql
from src.load_raw import DATA_DIR, find_tables

COUNT_COLUMN = re.compile(r"^(ap|ba|pe|tx)_(.+_)?n_|^has_")   # our own counts and flags: never NULL


@pytest.fixture(scope="module")
def db():
    try:
        read_sql("SELECT 1 AS ok")
    except Exception as error:                       # no database in this environment
        pytest.skip(f"database not reachable: {error}")


@pytest.fixture(scope="module")
def columns(db):
    return read_sql("""
        SELECT column_name, data_type FROM information_schema.columns
        WHERE table_schema = 'features' AND table_name = 'case_features'
    """)


def test_raw_row_counts_match_parquet(db):
    tables = find_tables(DATA_DIR) if DATA_DIR.exists() else {}
    if not tables:
        pytest.skip("Parquet files not available")
    for table, files in tables.items():
        parquet_rows = sum(pq.ParquetFile(f).metadata.num_rows for f in files)
        db_rows = read_sql(f"SELECT COUNT(*) AS n FROM raw.{table}").iloc[0, 0]
        assert db_rows == parquet_rows, table


def test_one_row_per_case(db):
    row = read_sql("""
        SELECT (SELECT COUNT(*) FROM features.case_features)                  AS n_rows,
               (SELECT COUNT(DISTINCT case_id) FROM features.case_features)  AS n_cases,
               (SELECT COUNT(*) FROM raw.base)                                AS n_base
    """).iloc[0]
    assert row["n_rows"] == row["n_cases"] == row["n_base"]


def test_no_outcome_time_or_date_columns(columns):
    names = set(columns["column_name"])
    assert not names & {"target", "week_num", "month", "date_decision"}
    assert not (columns["data_type"] == "date").any()       # every date became days before the decision


def test_counts_and_flags_never_null(columns):
    count_cols = [c for c in columns["column_name"] if COUNT_COLUMN.match(c)]
    assert count_cols, "no count columns found: check the name pattern"
    nulls = ", ".join(f"COUNT(*) - COUNT({c}) AS {c}" for c in count_cols)
    row = read_sql(f"SELECT {nulls} FROM features.case_features").iloc[0]
    assert (row == 0).all(), row[row != 0].to_dict()


def test_case_features_has_every_listed_feature(columns):
    path = Path(__file__).resolve().parents[1] / "docs/feature_list.json"
    if not path.exists():
        pytest.skip("no feature list yet")
    listed = [f["name"] for f in json.loads(path.read_text(encoding="utf-8"))["features"]]
    missing = sorted(set(listed) - set(columns["column_name"]))
    assert not missing, f"features in the contract but not in features.case_features: {missing}"