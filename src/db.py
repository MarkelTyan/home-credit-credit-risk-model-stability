### Database connection helper.

import os
from functools import lru_cache
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine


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


def read_sql(query: str, params: dict | None = None, **kwargs) -> pd.DataFrame:
    """Run a SELECT query and return the result as a DataFrame with Arrow-backed dtypes.

    Use :name placeholders for values, e.g.
        read_sql("SELECT * FROM raw.base WHERE week_num = :w", {"w": 10})
    """
    with get_engine().connect() as conn:
        return pd.read_sql(text(query), conn, params=params,
                           dtype_backend="pyarrow", **kwargs)


def read_sql_file(path: str | Path, params: dict | None = None, **kwargs) -> pd.DataFrame:
    """Run the SELECT query stored in a .sql file (e.g. sql/eda/...)."""
    return read_sql(Path(path).read_text(encoding="utf-8"), params, **kwargs)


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