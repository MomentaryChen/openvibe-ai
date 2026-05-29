"""Admin queries for LINE location cache."""

from __future__ import annotations

import os
import time
from typing import Any

from db import get_connection


def get_line_location_ttl_seconds() -> int:
    """Return configured LINE location cache TTL."""
    return int(os.getenv("LINE_LOCATION_CACHE_TTL_SECONDS", str(2 * 60 * 60)))


def mask_user_id(user_id: str) -> str:
    """Mask LINE user id for admin display."""
    if len(user_id) <= 4:
        return "****"
    return f"{'*' * (len(user_id) - 4)}{user_id[-4:]}"


def list_location_cache_entries(
    *,
    limit: int = 100,
    include_expired: bool = False,
) -> list[dict[str, Any]]:
    """List LINE location cache rows for admin UI.

    Args:
        limit: Maximum rows.
        include_expired: Include TTL-expired rows.

    Returns:
        Masked cache entry dictionaries.
    """
    ttl_seconds: int = get_line_location_ttl_seconds()
    now: float = time.time()
    min_updated_at: float = now - ttl_seconds

    with get_connection() as connection:
        if include_expired:
            cursor = connection.execute(
                """
                SELECT user_id, latitude, longitude, updated_at
                FROM line_location_cache
                ORDER BY updated_at DESC
                LIMIT %s
                """,
                (limit,),
            )
        else:
            cursor = connection.execute(
                """
                SELECT user_id, latitude, longitude, updated_at
                FROM line_location_cache
                WHERE updated_at >= %s
                ORDER BY updated_at DESC
                LIMIT %s
                """,
                (min_updated_at, limit),
            )
        rows: list[dict[str, Any]] = [dict(row) for row in cursor.fetchall()]

    entries: list[dict[str, Any]] = []
    for row in rows:
        updated_at: float = float(row["updated_at"])
        entries.append(
            {
                "user_id_masked": mask_user_id(str(row["user_id"])),
                "latitude": float(row["latitude"]),
                "longitude": float(row["longitude"]),
                "updated_at": updated_at,
                "is_expired": updated_at < min_updated_at,
            }
        )
    return entries


def count_valid_location_cache_entries() -> int:
    """Count non-expired LINE location cache rows."""
    ttl_seconds: int = get_line_location_ttl_seconds()
    min_updated_at: float = time.time() - ttl_seconds
    with get_connection() as connection:
        row: dict[str, object] | None = connection.execute(
            """
            SELECT COUNT(*) AS count
            FROM line_location_cache
            WHERE updated_at >= %s
            """,
            (min_updated_at,),
        ).fetchone()
    return int(row["count"]) if row is not None else 0


def delete_location_cache_entry(user_id_suffix: str) -> int:
    """Delete cache rows whose user_id ends with the given suffix.

    Args:
        user_id_suffix: Last characters of LINE user id (from masked display).

    Returns:
        Number of deleted rows.
    """
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM line_location_cache WHERE user_id LIKE %s",
            (f"%{user_id_suffix}",),
        )
        return int(cursor.rowcount)


def purge_expired_location_cache_admin() -> int:
    """Delete expired LINE location cache rows."""
    ttl_seconds: int = get_line_location_ttl_seconds()
    min_updated_at: float = time.time() - ttl_seconds
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM line_location_cache WHERE updated_at < %s",
            (min_updated_at,),
        )
        return int(cursor.rowcount)
