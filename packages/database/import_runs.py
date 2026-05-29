"""Import run tracking for open-data synchronization."""

from __future__ import annotations

import time
from typing import Any

from db import get_connection


def create_import_run(triggered_by: str = "system") -> int:
    """Create a pending import run record.

    Args:
        triggered_by: Actor label (system, admin, dry-run).

    Returns:
        New import run id.
    """
    started_at: float = time.time()
    with get_connection() as connection:
        row: dict[str, object] | None = connection.execute(
            """
            INSERT INTO import_runs (started_at, status, triggered_by)
            VALUES (%s, %s, %s)
            RETURNING id
            """,
            (started_at, "running", triggered_by),
        ).fetchone()
    if row is None:
        raise RuntimeError("Failed to create import run.")
    return int(row["id"])


def finish_import_run(
    run_id: int,
    status: str,
    rows_imported: int = 0,
    error_message: str | None = None,
) -> None:
    """Mark an import run as completed or failed.

    Args:
        run_id: Import run primary key.
        status: Final status (success, failed).
        rows_imported: Number of rows written.
        error_message: Optional failure detail.
    """
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE import_runs
            SET finished_at = %s,
                status = %s,
                rows_imported = %s,
                error_message = %s
            WHERE id = %s
            """,
            (time.time(), status, rows_imported, error_message, run_id),
        )


def list_import_runs(limit: int = 50) -> list[dict[str, Any]]:
    """Return recent import runs newest first.

    Args:
        limit: Maximum rows to return.

    Returns:
        Import run dictionaries.
    """
    with get_connection() as connection:
        cursor = connection.execute(
            """
            SELECT
                id,
                started_at,
                finished_at,
                status,
                rows_imported,
                error_message,
                triggered_by
            FROM import_runs
            ORDER BY id DESC
            LIMIT %s
            """,
            (limit,),
        )
        return [dict(row) for row in cursor.fetchall()]


def get_import_run_by_id(run_id: int) -> dict[str, Any] | None:
    """Return one import run by id."""
    with get_connection() as connection:
        row: dict[str, object] | None = connection.execute(
            """
            SELECT
                id,
                started_at,
                finished_at,
                status,
                rows_imported,
                error_message,
                triggered_by
            FROM import_runs
            WHERE id = %s
            """,
            (run_id,),
        ).fetchone()
    return dict(row) if row is not None else None


def get_latest_running_import() -> dict[str, Any] | None:
    """Return the newest import run still in running status."""
    with get_connection() as connection:
        row: dict[str, object] | None = connection.execute(
            """
            SELECT
                id,
                started_at,
                finished_at,
                status,
                rows_imported,
                error_message,
                triggered_by
            FROM import_runs
            WHERE status = 'running'
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()
    return dict(row) if row is not None else None


def get_latest_successful_import() -> dict[str, Any] | None:
    """Return the most recent successful import run, if any."""
    with get_connection() as connection:
        row: dict[str, object] | None = connection.execute(
            """
            SELECT
                id,
                started_at,
                finished_at,
                status,
                rows_imported,
                error_message,
                triggered_by
            FROM import_runs
            WHERE status = 'success'
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()
    return dict(row) if row is not None else None
