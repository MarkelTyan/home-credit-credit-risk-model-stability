"""Load the training Parquet files into PostgreSQL (schema raw).

Each table is loaded in one transaction: drop -> create -> COPY all its files
-> index -> check row count. If anything fails, the whole table is rolled back,
so a table is either complete or absent, never half-loaded.

Usage (from the project folder):
    docker compose run --rm pipeline python -m src.load_raw --list
    docker compose run --rm pipeline python -m src.load_raw --tables base
    docker compose run --rm pipeline python -m src.load_raw            # all tables
    docker compose run --rm pipeline python -m src.load_raw --definitions
"""
import argparse
import io
import re
import time
from collections import defaultdict
from pathlib import Path

import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.parquet as pq
from sqlalchemy import text

from src.db import get_engine

DATA_DIR = Path("data/raw/parquet_files/train")
DEFINITIONS_FILE = Path("data/raw/feature_definitions.csv")

# Integer columns whose values fit in SMALLINT (checked on the data: max 528).
SMALLINT_COLUMNS = {"week_num", "target", "num_group1", "num_group2"}
# Columns used for joins; they get an index after loading.
KEY_COLUMNS = ["case_id", "num_group1", "num_group2"]


def table_name(path: Path) -> str:
    """train_credit_bureau_a_2_10.parquet -> credit_bureau_a_2 (split files share a name)."""
    name = path.stem.removeprefix("train_")
    return re.sub(r"^(.*_\d+)_\d+$", r"\1", name)


def split_number(path: Path) -> int:
    """Number of a split file (..._10 -> 10), so files are loaded in numeric order."""
    match = re.search(r"_(\d+)$", path.stem)
    return int(match.group(1)) if match else 0


def find_tables(data_dir: Path) -> dict[str, list[Path]]:
    """Group the Parquet files in data_dir by table."""
    groups = defaultdict(list)
    for path in data_dir.glob("train_*.parquet"):
        groups[table_name(path)].append(path)
    return {t: sorted(files, key=split_number) for t, files in groups.items()}


def postgres_type(column: str, arrow_type: pa.DataType) -> str:
    """Choose the PostgreSQL column type.
    Text columns whose original name ends in a capital D, and date_decision → DATE format
    Integers → SMALLINT or INTEGER
    Decimals → DOUBLE PRECISION
    True/false → BOOLEAN
    Any other type → the script stops with an error.
    """
    if pa.types.is_string(arrow_type) or pa.types.is_large_string(arrow_type):
        if column == "date_decision" or column.endswith("D"):
            return "DATE"
        return "TEXT"
    if pa.types.is_integer(arrow_type):
        return "SMALLINT" if column.lower() in SMALLINT_COLUMNS else "INTEGER"
    if pa.types.is_floating(arrow_type):
        return "DOUBLE PRECISION"
    if pa.types.is_boolean(arrow_type):
        return "BOOLEAN"
    raise ValueError(f"No PostgreSQL type defined for {column} ({arrow_type})")


def load_table(table: str, files: list[Path], batch_size: int) -> None:
    schema = pq.read_schema(files[0])
    for path in files[1:]:
        if pq.read_schema(path).names != schema.names:
            raise ValueError(f"{path.name} has different columns from {files[0].name}")

    columns = [(field.name.lower(), postgres_type(field.name, field.type)) for field in schema]
    names = [name for name, _ in columns]
    expected_rows = sum(pq.ParquetFile(path).metadata.num_rows for path in files)
    target = f"raw.{table}"
    print(f"\n{target}: {len(files)} file(s), {len(columns)} columns, {expected_rows:,} rows")

    started = time.time()
    csv_options = pacsv.WriteOptions(include_header=False)
    with get_engine().begin() as conn:  # one transaction per table
        conn.execute(text(f"DROP TABLE IF EXISTS {target}"))
        column_sql = ", ".join(f"{name} {pg_type}" for name, pg_type in columns)
        conn.execute(text(f"CREATE TABLE {target} ({column_sql})"))

        cursor = conn.connection.driver_connection.cursor()  # psycopg cursor for COPY
        loaded = 0
        with cursor.copy(f"COPY {target} ({', '.join(names)}) FROM STDIN (FORMAT csv)") as copy:
            for path in files:
                for batch in pq.ParquetFile(path).iter_batches(batch_size=batch_size):
                    buffer = io.BytesIO()
                    pacsv.write_csv(batch, buffer, write_options=csv_options)
                    copy.write(buffer.getbuffer())
                    loaded += batch.num_rows
                    print(f"  {loaded:>12,} / {expected_rows:,} rows"
                          f"  ({time.time() - started:,.0f}s)", flush=True)

        keys = [c for c in KEY_COLUMNS if c in names]
        print(f"  indexing ({', '.join(keys)}) ...", flush=True)
        conn.execute(text(f"CREATE INDEX ON {target} ({', '.join(keys)})"))
        conn.execute(text(f"ANALYZE {target}"))

        count = conn.execute(text(f"SELECT COUNT(*) FROM {target}")).scalar_one()
        if count != expected_rows:
            raise RuntimeError(f"{target}: {count:,} rows in PostgreSQL, "
                               f"{expected_rows:,} in Parquet; rolled back")
    print(f"  done: {count:,} rows, matches Parquet ({time.time() - started:,.0f}s)")


def load_feature_definitions(path: Path = DEFINITIONS_FILE) -> None:
    df = pacsv.read_csv(path).to_pandas()
    df.rename(columns={"Variable": "variable_original", "Description": "description"}, inplace=True)
    df["variable"] = df["variable_original"].str.lower()
    duplicates = df.loc[df["variable"].duplicated(), "variable"].tolist()
    if duplicates:
        raise ValueError(f"Duplicate variable names after lower-casing: {duplicates}")

    with get_engine().begin() as conn:  # one transaction: replace + key, or nothing
        df.to_sql("feature_definitions", conn, schema="raw",
                           if_exists="replace", index=False)
        conn.execute(text("ALTER TABLE raw.feature_definitions ADD PRIMARY KEY (variable)"))
    print(f"raw.feature_definitions: {len(df)} rows loaded from {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Load training Parquet files into PostgreSQL.")
    parser.add_argument("--tables", nargs="+", help="tables to load (default: all)")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--batch-size", type=int, default=200_000,
                        help="rows per batch read from Parquet (lower it if memory runs short)")
    parser.add_argument("--list", action="store_true", help="list the tables found and exit")
    parser.add_argument("--definitions", action="store_true",
                        help="load feature_definitions.csv into raw.feature_definitions and exit")
    parser.add_argument("--definitions-file", type=Path, default=DEFINITIONS_FILE)
    args = parser.parse_args()

    if args.definitions:
            load_feature_definitions(args.definitions_file)
            return
    
    tables = find_tables(args.data_dir)
    if not tables:
        raise SystemExit(f"No train_*.parquet files found in {args.data_dir}")

    # Smallest tables first, so errors show up quickly and the huge table comes last.
    by_size = sorted(tables, key=lambda t: sum(p.stat().st_size for p in tables[t]))

    if args.list:
        for t in by_size:
            rows = sum(pq.ParquetFile(p).metadata.num_rows for p in tables[t])
            print(f"{t:22s} {len(tables[t]):>3} file(s) {rows:>14,} rows")
        return

    chosen = args.tables or by_size
    unknown = set(chosen) - set(tables)
    if unknown:
        raise SystemExit(f"Unknown table(s): {', '.join(sorted(unknown))}. Use --list to see them.")

    for table in chosen:
        load_table(table, tables[table], args.batch_size)
    print(f"\nLoaded {len(chosen)} table(s).")


if __name__ == "__main__":
    main()