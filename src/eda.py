"""Helpers for exploratory queries that must run once per raw table.

Instead of typing table names into SQL, the tables are read from PostgreSQL's
own catalogue (information_schema), and a SQL template is run for each one.

Placeholders a template can use (filled in by run_per_table):
    {table}   the table, e.g. "raw"."applprev_1"
    {keys}    its key columns, e.g. "case_id", "num_group1" (depends on depth)
    {parent}  for depth-2 tables: the depth-1 parent, e.g. "raw"."applprev_1"
    {column}  a column, when the rows passed in have a column_name

Typical use in a notebook:
    tables = raw_tables()
    result = run_per_table(ROOT / "sql/eda/02_table_structure.sql", tables)
    # once per column: pass rows with table_name, depth and column_name
    result = run_per_table(ROOT / "sql/eda/09_numeric_profile.sql", numeric_columns)
"""
import time
from pathlib import Path

import pandas as pd
from psycopg import sql
from sqlalchemy import text

from src.db import get_engine, read_sql

KEY_COLUMNS = {
    0: ["case_id"],
    1: ["case_id", "num_group1"],
    2: ["case_id", "num_group1", "num_group2"],
}


def raw_tables(schema: str = "raw", exclude: tuple[str, ...] = ("base",)) -> pd.DataFrame:
    """Tables keyed by case_id in the schema, with depth, column count and parent.

    depth is derived from the columns: num_group2 -> 2, num_group1 -> 1, else 0.
    parent (depth-2 tables only) follows the naming convention x_2 -> x_1.
    Tables without a case_id column (e.g. feature_definitions) are left out.
    """
    tables = read_sql("""
        SELECT table_name,
               CASE WHEN bool_or(column_name = 'num_group2') THEN 2
                    WHEN bool_or(column_name = 'num_group1') THEN 1
                    ELSE 0
               END        AS depth,
               COUNT(*)   AS n_columns
        FROM information_schema.columns
        WHERE table_schema = :schema
        GROUP BY table_name
        HAVING bool_or(column_name = 'case_id')
        ORDER BY depth, table_name
    """, {"schema": schema})
    tables = tables[~tables["table_name"].isin(exclude)].reset_index(drop=True)

    parent = tables["table_name"].str.replace(r"_2$", "_1", regex=True)
    tables["parent"] = parent.where(tables["depth"] == 2)
    missing = set(tables["parent"].dropna()) - set(tables["table_name"])
    if missing:
        raise ValueError(f"Parent table(s) not found: {sorted(missing)}")
    return tables


def _placeholders(row, schema: str) -> dict:
    """The values for {table}, {keys} and {parent} for one table."""
    values = {
        "table": sql.Identifier(schema, row.table_name),
        "keys": sql.SQL(", ").join(sql.Identifier(c) for c in KEY_COLUMNS[row.depth]),
    }
    if isinstance(getattr(row, "parent", None), str):
        values["parent"] = sql.Identifier(schema, row.parent)
    if isinstance(getattr(row, "column_name", None), str):
        values["column"] = sql.Identifier(row.column_name)
    return values


def run_per_table(template_path: str | Path, tables: pd.DataFrame,
                  schema: str = "raw", params: dict | None = None) -> pd.DataFrame:
    """Run a SQL template once per row of `tables` and stack the results.

    Rows need table_name and depth; add column_name to run once per column.
    Each result gets the identifying columns (table_name, depth, column_name) in front.
    :name placeholders in the template can be filled with params.
    """
    template = sql.SQL(Path(template_path).read_text(encoding="utf-8"))
    per_column = "column_name" in tables.columns
    results = []
    with get_engine().connect() as conn:
        driver_conn = conn.connection.driver_connection   # psycopg connection, to quote names
        for row in tables.itertuples():
            started = time.time()
            query = template.format(**_placeholders(row, schema)).as_string(driver_conn)
            result = pd.read_sql(text(query), conn, params=params, dtype_backend="pyarrow")
            result.insert(0, "table_name", row.table_name)
            result.insert(1, "depth", row.depth)
            if per_column:
                result.insert(2, "column_name", row.column_name)
            results.append(result)
            label = f"{row.table_name}.{row.column_name}" if per_column else row.table_name
            print(f"{label:55s} {time.time() - started:6.1f}s", flush=True)
    return pd.concat(results, ignore_index=True)