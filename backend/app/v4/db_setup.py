"""Apply the SCC v4 source-side physical PostgreSQL schema migrations cleanly."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

from sqlalchemy import Engine, create_engine, text

SQL_DIR = Path(__file__).resolve().parents[2] / "migrations_v4" / "sql"

SOURCE_SIDE_SCHEMAS = (
    "platform",
    "organisation",
    "commercial",
    "supplier",
    "document",
    "contract",
    "procurement",
    "quality",
    "maintenance",
    "finance",
    "trade",
    "risk",
    "communication",
)

EXPECTED_TABLE_COUNT = 149


def apply_v4_schema(engine: Engine) -> list[str]:
    """Execute all SQL files in backend/migrations_v4/sql/ in sorted order."""
    files = sorted(SQL_DIR.glob("*.sql"))
    if not files:
        raise FileNotFoundError(f"No v4 SQL migration files found in {SQL_DIR}")
    applied: list[str] = []
    with engine.begin() as conn:
        for path in files:
            sql_text = path.read_text(encoding="utf-8")
            # Escape literal '%' (e.g. inside plpgsql format/RAISE EXCEPTION) for psycopg3
            conn.exec_driver_sql(sql_text.replace("%", "%%"))
            applied.append(path.name)
        app_pw = os.environ.get("V4_APP_DB_PASSWORD", "").strip()
        if app_pw:
            escaped_pw = app_pw.replace("'", "''")
            conn.exec_driver_sql(f"ALTER ROLE scc_app WITH PASSWORD '{escaped_pw}'")
        # Also allow scc_app to read the current DB if CONNECT wasn't default
        db_name = conn.execute(text("SELECT current_database()")).scalar_one()
        conn.exec_driver_sql(f'GRANT CONNECT ON DATABASE "{db_name}" TO scc_app')
    return applied


def build_readonly_app_url(owner_url: str, app_user: str = "scc_app", app_password: str | None = None) -> str:
    """Derive a read-only scc_app connection URL from V4_DB_URL when V4_APP_DB_URL is not set."""
    explicit = os.environ.get("V4_APP_DB_URL", "").strip()
    if explicit:
        return explicit
    pw = (app_password if app_password is not None else os.environ.get("V4_APP_DB_PASSWORD", "")).strip()
    parts = urlsplit(owner_url)
    host = parts.hostname or "127.0.0.1"
    port_part = f":{parts.port}" if parts.port else ""
    auth = f"{quote(app_user)}:{quote(pw)}" if pw else quote(app_user)
    netloc = f"{auth}@{host}{port_part}"
    return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))


def create_v4_readonly_engine(owner_url: str, app_password: str | None = None) -> Engine:
    """Create a SQLAlchemy engine connecting as the non-superuser NOBYPASSRLS scc_app role."""
    url = build_readonly_app_url(owner_url, app_password=app_password)
    return create_engine(url, pool_pre_ping=True)


def count_v4_tables(engine: Engine) -> dict[str, int]:
    """Return table count per v4 source-side schema."""
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT table_schema, count(*)::int AS cnt
                FROM information_schema.tables
                WHERE table_type = 'BASE TABLE'
                  AND table_schema = ANY(:schemas)
                GROUP BY table_schema
                ORDER BY table_schema
                """
            ),
            {"schemas": list(SOURCE_SIDE_SCHEMAS)},
        ).all()
    return {r[0]: r[1] for r in rows}
