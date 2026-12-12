"""Load the two Phase 1 datasets into Neon with lossless shared columns.

Run with the project virtual environment and pass the local dataset directory.
The direct connection is read from DATABASE_URL_UNPOOLED. Each table is loaded
in one transaction, so a failed COPY does not leave partial rows.
"""
import argparse
import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

import pandas as pd
import psycopg
from dotenv import load_dotenv
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env.local")
load_dotenv(ROOT / ".env")
SCHEMA = "retail_phase1"
ENUM_COLUMNS = ("family", "city", "state", "type", "transactions_fill_method", "day_name")
HOLIDAY_COLUMNS = ("holiday_type", "holiday_locale", "holiday_locale_name", "holiday_description", "holiday_transferred")
SMALL_COLUMNS = {
    "store_nbr", "onpromotion", "cluster", "transactions_missing", "oil_price_missing",
    "is_holiday", "is_national_holiday", "is_regional_holiday", "is_local_holiday",
    "is_event", "is_work_day", "sales_extreme_flag", "is_earthquake_period", "year",
    "month", "day", "day_of_week", "week_of_year", "quarter", "is_weekend", "is_payday",
}
FLOAT_COLUMNS = {"sales", "oil_price", "sales_log1p"}
INTEGER_COLUMNS = {"id", "transactions"}
EXPECTED_ROWS = 3_000_888
STORAGE_CEILING = 1_000_000_000


def read_inputs(folder):
    before = pd.read_csv(folder / "train_sales_transactions_oil_holidays_merged.csv", low_memory=False,
                         dtype={col: "string" for col in HOLIDAY_COLUMNS}, float_precision="round_trip")
    after = pd.read_pickle(folder / "preparation_checkpoint.pkl")
    if len(before) != EXPECTED_ROWS or len(after) != EXPECTED_ROWS or not before.id.equals(after.id):
        raise ValueError("The source datasets do not have matching expected row IDs and counts.")
    if before.id.duplicated().any():
        raise ValueError("The source IDs are not unique.")
    for col in before.columns:
        if col == "date":
            left, right = pd.to_datetime(before[col]), after[col]
        elif col in HOLIDAY_COLUMNS:
            left, right = before[col].fillna("No Event"), after[col].astype("string")
        elif col in ("transactions", "oil_price"):
            mask = before[col].notna()
            left, right = before.loc[mask, col], after.loc[mask, col]
        elif col in FLOAT_COLUMNS or col in INTEGER_COLUMNS or col in SMALL_COLUMNS:
            left, right = pd.to_numeric(before[col]), pd.to_numeric(after[col])
        else:
            left, right = before[col].astype("string"), after[col].astype("string")
        if not left.reset_index(drop=True).equals(right.reset_index(drop=True)):
            # Numeric dtype differences such as float64 vs int64 are harmless.
            if not ((left.reset_index(drop=True) == right.reset_index(drop=True)) |
                    (left.reset_index(drop=True).isna() & right.reset_index(drop=True).isna())).all():
                raise ValueError(f"The shared column {col} cannot be reconstructed without data loss.")
    for frame in (before, after):
        for col in set(frame.columns) & SMALL_COLUMNS:
            values = pd.to_numeric(frame[col], errors="raise")
            if values.min() < -32768 or values.max() > 32767:
                raise ValueError(f"Column {col} exceeds the storage type range.")
        for col in frame.select_dtypes(include=["object", "string", "category"]).columns:
            if frame[col].astype("string").eq("\\N").fillna(False).any():
                raise ValueError(f"Column {col} contains the reserved COPY null marker.")
    before["transactions"] = before["transactions"].astype("Int64")
    after_cols = ["id", "transactions", "oil_price"] + [col for col in after.columns if col not in before.columns]
    return before, after, after[after_cols]


def column_type(col):
    if col in ENUM_COLUMNS:
        return sql.SQL("{}.{}").format(sql.Identifier(SCHEMA), sql.Identifier(col + "_value"))
    if col == "date":
        return sql.SQL("date")
    if col in SMALL_COLUMNS:
        return sql.SQL("smallint")
    if col in INTEGER_COLUMNS:
        return sql.SQL("integer")
    if col in FLOAT_COLUMNS:
        return sql.SQL("double precision")
    return sql.SQL("text")


def qualified(name):
    return sql.SQL("{}.{}").format(sql.Identifier(SCHEMA), sql.Identifier(name))


def initialize(conn, before, after, delta):
    conn.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(SCHEMA)))
    conn.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    for col in ENUM_COLUMNS:
        exists = conn.execute("SELECT EXISTS (SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace WHERE n.nspname=%s AND t.typname=%s)", (SCHEMA, col + "_value")).fetchone()[0]
        values = set()
        for frame in (before, after):
            if col in frame:
                values.update(frame[col].dropna().astype(str).unique())
        if not exists:
            labels = sql.SQL(", ").join(sql.Literal(value) for value in sorted(values))
            conn.execute(sql.SQL("CREATE TYPE {}.{} AS ENUM ({})").format(sql.Identifier(SCHEMA), sql.Identifier(col + "_value"), labels))
        else:
            actual = {r[0] for r in conn.execute("SELECT e.enumlabel FROM pg_enum e JOIN pg_type t ON t.oid=e.enumtypid JOIN pg_namespace n ON n.oid=t.typnamespace WHERE n.nspname=%s AND t.typname=%s", (SCHEMA, col + "_value"))}
            if actual != values:
                raise ValueError(f"Existing enum {col} does not match the local datasets.")
    for name, frame in (("before_data", before), ("cleaned_data", delta)):
        cols = sql.SQL(", ").join(sql.SQL("{} {}").format(sql.Identifier(col), column_type(col)) for col in frame.columns)
        conn.execute(sql.SQL("CREATE TABLE IF NOT EXISTS {} ({})").format(qualified(name), cols))
    conn.commit()


def load_table(conn, name, frame):
    table = qualified(name)
    count = conn.execute(sql.SQL("SELECT count(*) FROM {}").format(table)).fetchone()[0]
    if count == len(frame):
        print(f"{name}: existing complete row count {count}, validating below", flush=True)
        return
    if count:
        raise ValueError(f"{name} has an unexpected {count} rows; refusing to overwrite it.")
    size = conn.execute("SELECT pg_database_size(current_database())").fetchone()[0]
    projected = 425_300_000 if name == "before_data" else 414_300_000
    if size + projected + 50_000_000 > STORAGE_CEILING:
        raise ValueError(f"Insufficient estimated free storage for {name}: database {size} bytes.")
    statement = sql.SQL("INSERT INTO {} SELECT * FROM json_populate_recordset(NULL::{}, convert_from(pgp_sym_decrypt_bytea(%s, %s), 'UTF8')::json)").format(table, table)
    gpg = os.environ.get("GPG_BINARY", "C:/Program Files/Git/usr/bin/gpg.exe")
    phrase = secrets.token_hex(24)
    with tempfile.TemporaryDirectory() as temporary_home:
        # Git for Windows ships an MSYS executable, which expects /c/... paths.
        home = '/' + temporary_home[0].lower() + temporary_home[2:].replace('\\', '/')
        for start in range(0, len(frame), 50_000):
            part = frame.iloc[start:start + 50_000].astype(object)
            part = part.where(pd.notna(part), None)
            payload = json.dumps(part.to_dict("records"), ensure_ascii=False,
                                 separators=(",", ":"), allow_nan=False,
                                 default=lambda value: value.isoformat()).encode("utf-8")
            result = subprocess.run([gpg, "--homedir", home, "--batch", "--yes",
                                     "--pinentry-mode", "loopback", "--passphrase", phrase,
                                     "--symmetric", "--cipher-algo", "AES128",
                                     "--compress-algo", "ZLIB", "--compress-level", "6"],
                                    input=payload, capture_output=True, check=True)
            conn.execute(statement, (result.stdout, phrase))
            print(f"{name}: received {min(start + 50_000, len(frame)):,} of {len(frame):,}", flush=True)
    conn.execute(sql.SQL("CREATE UNIQUE INDEX {} ON {} (id)").format(sql.Identifier(name + "_id_idx"), table))
    actual = conn.execute(sql.SQL("SELECT count(*) FROM {}").format(table)).fetchone()[0]
    if actual != len(frame):
        raise ValueError(f"COPY count mismatch for {name}.")
    conn.commit()
    print(f"{name}: committed {actual:,} rows", flush=True)


def publish_views(conn, before, after):
    before_fields = sql.SQL(", ").join(sql.SQL("b.{}").format(sql.Identifier(col)) for col in before.columns)
    after_fields = []
    for col in after.columns:
        if col in HOLIDAY_COLUMNS:
            after_fields.append(sql.SQL("COALESCE(b.{}::text, 'No Event') AS {}").format(sql.Identifier(col), sql.Identifier(col)))
        elif col in ("transactions", "oil_price") or col not in before.columns:
            after_fields.append(sql.SQL("c.{}").format(sql.Identifier(col)))
        else:
            after_fields.append(sql.SQL("b.{}").format(sql.Identifier(col)))
    conn.execute(sql.SQL("CREATE OR REPLACE VIEW public.sales_before_cleaning AS SELECT {} FROM {} b").format(before_fields, qualified("before_data")))
    conn.execute(sql.SQL("CREATE OR REPLACE VIEW public.sales_after_cleaning AS SELECT {} FROM {} b JOIN {} c USING (id)").format(sql.SQL(", ").join(after_fields), qualified("before_data"), qualified("cleaned_data")))
    for name in ("sales_before_cleaning", "sales_after_cleaning"):
        n, minimum, maximum, total = conn.execute(sql.SQL("SELECT count(*), min(id), max(id), sum(sales) FROM public.{}").format(sql.Identifier(name))).fetchone()
        if n != len(before) or minimum != int(before.id.min()) or maximum != int(before.id.max()) or abs(total - before.sales.sum()) > 0.1:
            raise ValueError(f"Validation failed for {name}: count, ID bounds, or sales sum differs.")
        print(f"{name}: count={n}, id range={minimum}..{maximum}, sales sum={total}", flush=True)
        expected = before if name == "sales_before_cleaning" else after
        sample = expected.sample(n=128, random_state=901).set_index("id")
        rows = conn.execute(sql.SQL("SELECT * FROM public.{} WHERE id = ANY(%s)").format(sql.Identifier(name)), (sample.index.tolist(),)).fetchall()
        if len(rows) != len(sample):
            raise ValueError(f"Sample row count mismatch in {name}.")
        for row in rows:
            source = sample.loc[row[0]]
            for col, value in zip(expected.columns[1:], row[1:]):
                reference = source[col]
                if pd.isna(reference):
                    if value is not None:
                        raise ValueError(f"Sample mismatch in {name}.{col}.")
                elif col == "date":
                    if pd.Timestamp(value) != pd.Timestamp(reference):
                        raise ValueError(f"Sample mismatch in {name}.{col}.")
                elif value != reference:
                    raise ValueError(f"Sample mismatch in {name}.{col}.")
        print(f"{name}: all columns matched in 128 sampled rows", flush=True)
    print("database_bytes", conn.execute("SELECT pg_database_size(current_database())").fetchone()[0], flush=True)
    conn.commit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_directory", type=Path)
    args = parser.parse_args()
    before, after, delta = read_inputs(args.dataset_directory)
    print("Inputs checked. Starting Neon load.", flush=True)
    url = os.environ.get("DATABASE_URL_UNPOOLED")
    if not url:
        raise ValueError("DATABASE_URL_UNPOOLED is required for the bulk load.")
    with psycopg.connect(url, connect_timeout=30) as conn:
        if not conn.execute("SELECT pg_try_advisory_lock(1793794997)").fetchone()[0]:
            raise RuntimeError("Another loader is running.")
        initialize(conn, before, after, delta)
        load_table(conn, "before_data", before)
        load_table(conn, "cleaned_data", delta)
        publish_views(conn, before, after)


if __name__ == "__main__":
    main()
