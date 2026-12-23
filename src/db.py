### Database connection helper.

import os
from functools import lru_cache
from pathlib import Path

import pandas as pd
import pyarrow as pa
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine

# PostgreSQL type codes -> Arrow types. Types not listed are inferred by pyarrow.
PG_TO_ARROW = {
    16: pa.bool_(),             # boolean
    21: pa.int16(),             # smallint
    23: pa.int32(),             # integer
    20: pa.int64(),             # bigint (e.g. COUNT(*), SUM of integers)
    700: pa.float32(),          # real
    701: pa.float64(),          # double precision
    1700: pa.float64(),         # numeric (e.g. AVG of integers) -> plain float
    25: pa.string(),            # text
    1043: pa.string(),          # varchar
    1082: pa.date32(),          # date
    1114: pa.timestamp("us"),   # timestamp
}

def _setting(name: str, default: str | None = None) -> str:
    """Read one setting from the environment, with a clear error if it is missing."""
    value = os.environ.get(name, default)
    if value is None:
        raise RuntimeError(
            f"Environment variable {name} is not set. "
            "Check .env and the env_file line in docker-compose.yml."
        )
    return value


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the (single, shared) SQLAlchemy engine for the project database."""
    url = URL.create(
        drivername="postgresql+psycopg",
        username=_setting("POSTGRES_USER"),
        password=_setting("POSTGRES_PASSWORD"),
        host=_setting("POSTGRES_HOST", "localhost"),
        port=int(_setting("POSTGRES_PORT", "5432")),
        database=_setting("POSTGRES_DB"),
    )
    return create_engine(url, pool_pre_ping=True)


def read_sql(query: str, params: dict | None = None) -> pd.DataFrame:
    """Run a SELECT query and return a DataFrame with Arrow-backed dtypes.

    Column types follow the PostgreSQL result types, so DATE columns become
    real dates (pandas' own read_sql would turn them into strings).
    Use :name placeholders for values, e.g.
        read_sql("SELECT * FROM raw.base WHERE week_num = :w", {"w": 10})
    """
    with get_engine().connect() as conn:
        result = conn.execute(text(query), params or {})
        description = result.cursor.description   # name and type code of each column
        rows = result.fetchall()

    columns = list(zip(*rows)) if rows else [()] * len(description)
    arrays = []
    for col, values in zip(description, columns):
        if col.type_code == 1700:                  # numeric arrives as Decimal objects
            values = [None if v is None else float(v) for v in values]
        arrays.append(pa.array(values, type=PG_TO_ARROW.get(col.type_code)))
    table = pa.Table.from_arrays(arrays, names=[col.name for col in description])
    return table.to_pandas(types_mapper=pd.ArrowDtype)


def read_sql_file(path: str | Path, params: dict | None = None, **kwargs) -> pd.DataFrame:
    """Run the SELECT query stored in a .sql file (e.g. sql/eda/...)."""
    return read_sql(Path(path).read_text(encoding="utf-8"), params)


def execute(statement: str, params: dict | None = None) -> None:
    """Run one statement that changes something (CREATE, INSERT, DROP...) and commit it."""
    with get_engine().begin() as conn:
        conn.execute(text(statement), params or {})


if __name__ == "__main__":
    # Quick connection test
    print(read_sql("SELECT version() AS postgres_version").iloc[0, 0])
    print(read_sql("""
        SELECT schema_name
        FROM information_schema.schemata
        WHERE schema_name IN ('raw', 'features', 'results')
        ORDER BY schema_name
    """))