"""PostgreSQL database utilities for POI and LINE location cache storage."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import psycopg
from psycopg import Connection
from psycopg.rows import dict_row

ROOT_ENV_PATH: Path = Path(__file__).resolve().parents[2] / ".env"
_env_loaded: bool = False


def load_env_file() -> None:
    """Load environment variables from repository root `.env` if present."""
    global _env_loaded
    if _env_loaded:
        return
    _env_loaded = True
    if not ROOT_ENV_PATH.exists():
        return

    for raw_line in ROOT_ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def get_database_url() -> str:
    """Return PostgreSQL connection URL from environment.

    Returns:
        DATABASE_URL value.

    Raises:
        RuntimeError: When DATABASE_URL is missing or blank.
    """
    load_env_file()
    database_url: str = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is required (example: postgresql://openvibe:openvibe@localhost:5432/openvibe)"
        )
    return database_url


@contextmanager
def get_connection() -> Iterator[Connection[dict[str, object]]]:
    """Yield a PostgreSQL connection with safe commit/rollback handling.

    Yields:
        Open psycopg connection using dict rows.
    """
    connection: Connection[dict[str, object]] = psycopg.connect(
        get_database_url(),
        row_factory=dict_row,
        connect_timeout=10,
    )
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_database() -> None:
    """Initialize PostgreSQL schema and indexes for POI and location cache queries."""
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS pois (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                latitude DOUBLE PRECISION NOT NULL,
                longitude DOUBLE PRECISION NOT NULL,
                vibe_tags TEXT NOT NULL,
                description TEXT NOT NULL,
                is_active BOOLEAN NOT NULL DEFAULT TRUE
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_pois_latitude ON pois (latitude)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_pois_longitude ON pois (longitude)"
        )
        connection.execute("CREATE INDEX IF NOT EXISTS idx_pois_type ON pois (type)")
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS line_location_cache (
                user_id TEXT PRIMARY KEY,
                latitude DOUBLE PRECISION NOT NULL,
                longitude DOUBLE PRECISION NOT NULL,
                updated_at DOUBLE PRECISION NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_line_location_cache_updated_at
            ON line_location_cache (updated_at)
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS import_runs (
                id SERIAL PRIMARY KEY,
                started_at DOUBLE PRECISION NOT NULL,
                finished_at DOUBLE PRECISION,
                status TEXT NOT NULL,
                rows_imported INTEGER NOT NULL DEFAULT 0,
                error_message TEXT,
                triggered_by TEXT NOT NULL DEFAULT 'system'
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS poi_audit_log (
                id SERIAL PRIMARY KEY,
                poi_id INTEGER,
                action TEXT NOT NULL,
                actor TEXT NOT NULL,
                diff_json TEXT NOT NULL,
                created_at DOUBLE PRECISION NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_poi_audit_log_poi_id ON poi_audit_log (poi_id)"
        )
        from recommendation_logs import ensure_recommendation_logs_schema
        from third_party_limits_store import ensure_schema

        ensure_schema()
        ensure_recommendation_logs_schema()
        _ensure_pois_is_active_column(connection)


def _ensure_pois_is_active_column(connection: Connection[dict[str, object]]) -> None:
    """Add is_active column to pois when upgrading an existing database."""
    row: dict[str, object] | None = connection.execute(
        """
        SELECT 1
        FROM information_schema.columns
        WHERE table_name = 'pois' AND column_name = 'is_active'
        """
    ).fetchone()
    if row is not None:
        return
    connection.execute(
        "ALTER TABLE pois ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE"
    )
