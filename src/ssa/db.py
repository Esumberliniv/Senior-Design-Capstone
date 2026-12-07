"""SQLite connection helpers."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "student_success.db"
RAW_DIR = ROOT / "data" / "raw"
SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def get_connection(db_path: str | Path = DB_PATH) -> sqlite3.Connection:
    """Open a connection with foreign keys enforced and dict-like rows."""
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    """Drop every existing table and view, then create them from schema.sql."""
    conn.execute("PRAGMA foreign_keys = OFF")
    existing = conn.execute("SELECT type, name FROM sqlite_master "
                            "WHERE type IN ('view', 'table') AND name NOT LIKE 'sqlite_%' ORDER BY type DESC").fetchall()
    for kind, name in existing:                      # views first, then tables
        conn.execute(f'DROP {kind.upper()} "{name}"')
    conn.executescript(SCHEMA_PATH.read_text())
    conn.execute("PRAGMA foreign_keys = ON")


def query_df(conn: sqlite3.Connection, sql: str, params: dict | tuple = ()) -> pd.DataFrame:
    """Run a SELECT and return a DataFrame."""
    return pd.read_sql_query(sql, conn, params=params)


def scalar(conn: sqlite3.Connection, sql: str, params: dict | tuple = ()):
    """Run a query that returns one value, e.g. SELECT COUNT(*) ..."""
    return conn.execute(sql, params).fetchone()[0]


def table_counts(conn: sqlite3.Connection) -> pd.DataFrame:
    """Row count for every table (one query)."""
    names = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    sql = " UNION ALL ".join(f"SELECT '{n}' AS \"table\", COUNT(*) AS \"rows\" FROM \"{n}\"" for n in names)
    return query_df(conn, sql)


def foreign_key_problems(conn: sqlite3.Connection) -> list[tuple]:
    """Return rows from PRAGMA foreign_key_check (empty list means clean)."""
    return [tuple(r) for r in conn.execute("PRAGMA foreign_key_check").fetchall()]
