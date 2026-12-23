### Database connection helper.

import os
from functools import lru_cache
from pathlib import Path
import tempfile

import pyarrow.csv as pacsv
import pyarrow.parquet as pq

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


def export_query(query: str, path: str | Path) -> Path:
    """Run a large SELECT with PostgreSQL COPY and save the result as Parquet.

    PostgreSQL writes CSV and pyarrow parses it, both in compiled code, so no
    Python object is made per value (unlike read_sql). Column types come from
    the query's own result types, found with a LIMIT 0 run, so dates stay dates
    and numbers stay numbers.
    COPY cannot take :name parameters: put values into the query with
    psycopg.sql.Literal instead.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    query = query.strip().rstrip(";")              # it is used as a subquery
    with get_engine().connect() as conn:
        pg = conn.connection.driver_connection     # the psycopg connection itself
        with pg.cursor() as cur:                   # column names and types, no rows
            cur.execute(f"SELECT * FROM ({query}) AS q LIMIT 0")
            columns = {c.name: PG_TO_ARROW.get(c.type_code, pa.string()) for c in cur.description}
        with tempfile.NamedTemporaryFile(suffix=".csv") as tmp:
            with pg.cursor() as cur, cur.copy(f"COPY ({query}) TO STDOUT WITH (FORMAT csv)") as copy:
                for block in copy:                 # streamed straight to disk
                    tmp.write(block)
            tmp.flush()
            table = pacsv.read_csv(
                tmp.name,
                read_options=pacsv.ReadOptions(column_names=list(columns)),
                convert_options=pacsv.ConvertOptions(
                    column_types=columns,
                    null_values=[""],                    # PostgreSQL writes NULL as an empty field
                    strings_can_be_null=True,
                    quoted_strings_can_be_null=False,    # but a real empty text value as ""
                    true_values=["t"], false_values=["f"]))
    pq.write_table(table, path)
    return path

def _to_arrow(rows, description) -> pa.Table:
    """Turn one batch of rows into an Arrow table, with types from the PostgreSQL result."""
    columns = list(zip(*rows)) if rows else [()] * len(description)
    arrays = []
    for col, values in zip(description, columns):
        if col.type_code == 1700:                  # numeric arrives as Decimal objects
            values = [None if v is None else float(v) for v in values]
        arrays.append(pa.array(values, type=PG_TO_ARROW.get(col.type_code)))
    return pa.Table.from_arrays(arrays, names=[col.name for col in description])


def read_sql(query: str, params: dict | None = None, batch_size: int = 50_000) -> pd.DataFrame:
    """Run a SELECT query and return a DataFrame with Arrow-backed dtypes.

    Column types follow the PostgreSQL result types, so DATE columns become
    real dates (pandas' own read_sql would turn them into strings).
    Rows are streamed from a server-side cursor in batches of batch_size and
    converted to Arrow one batch at a time, so wide or long results fit in memory.
    Use :name placeholders for values, e.g.
        read_sql("SELECT * FROM raw.base WHERE week_num = :w", {"w": 10})
    """
    batches = []
    with get_engine().connect() as conn:
        conn.execution_options(stream_results=True, max_row_buffer=batch_size)
        result = conn.execute(text(query), params or {})
        description = result.cursor.description   # name and type code of each column
        while rows := result.fetchmany(batch_size):
            batches.append(_to_arrow(rows, description))
    if not batches:                                # no rows: keep the columns and types
        batches = [_to_arrow([], description)]
    # A column whose type pyarrow had to guess can come out as "null" in an all-empty batch;
    # promote_options lets such batches join the others.
    table = pa.concat_tables(batches, promote_options="default")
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