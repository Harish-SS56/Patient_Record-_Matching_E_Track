"""Connections and the plain-SQL migration runner. All SQL in this package is parameterised."""
from __future__ import annotations

import re
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import config


def connect(url: str | None = None, *, autocommit: bool = False, dict_rows: bool = False) -> psycopg.Connection:
    kwargs = {"autocommit": autocommit}
    if dict_rows:
        kwargs["row_factory"] = dict_row
    return psycopg.connect(url or config.database_url(), **kwargs)


_MIGRATION_RE = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")


def migration_files(directory: Path | None = None) -> list[Path]:
    directory = directory or config.MIGRATIONS_DIR
    files = sorted(p for p in directory.glob("*.sql") if _MIGRATION_RE.match(p.name))
    return files


def migrate(conn: psycopg.Connection, directory: Path | None = None) -> list[str]:
    """Apply every migration not yet recorded, each in its own transaction. Returns applied names."""
    with conn.transaction():
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migration ("
            " name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
    done = {r[0] for r in conn.execute("SELECT name FROM schema_migration").fetchall()}
    applied = []
    for path in migration_files(directory):
        if path.name in done:
            continue
        sql = path.read_text(encoding="utf-8")
        with conn.transaction():
            conn.execute(sql)
            conn.execute("INSERT INTO schema_migration (name) VALUES (%s)", (path.name,))
        applied.append(path.name)
    return applied


def pending_migrations(conn: psycopg.Connection, directory: Path | None = None) -> list[str]:
    """Names of migrations that exist on disk but are not recorded in the database (everything, for a database never migrated)."""
    exists = conn.execute("SELECT to_regclass('public.schema_migration') IS NOT NULL").fetchone()[0]
    done = {r[0] for r in conn.execute("SELECT name FROM schema_migration").fetchall()} if exists else set()
    return [p.name for p in migration_files(directory) if p.name not in done]


def reset_schema(conn: psycopg.Connection) -> None:
    """Drop everything in the public schema. Used by tests and `linkage reset` only."""
    with conn.transaction():
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
