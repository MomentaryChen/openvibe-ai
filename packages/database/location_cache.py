"""PostgreSQL-backed LINE user location cache."""

from __future__ import annotations

import time
from dataclasses import dataclass

from db import get_connection


@dataclass(slots=True)
class CachedUserLocation:
    """Durable location cache entry for one LINE user."""

    latitude: float
    longitude: float
    updated_at: float


def set_location_cache(
    user_id: str,
    latitude: float,
    longitude: float,
    updated_at: float,
) -> None:
    """Upsert user location into PostgreSQL cache layer.

    Args:
        user_id: LINE user identifier.
        latitude: User latitude in decimal degrees.
        longitude: User longitude in decimal degrees.
        updated_at: Unix timestamp when location was captured.
    """
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO line_location_cache (user_id, latitude, longitude, updated_at)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (user_id) DO UPDATE SET
                latitude = EXCLUDED.latitude,
                longitude = EXCLUDED.longitude,
                updated_at = EXCLUDED.updated_at
            """,
            (user_id, latitude, longitude, updated_at),
        )


def get_cached_location(
    user_id: str,
    ttl_seconds: int,
) -> CachedUserLocation | None:
    """Return cached location if not expired by TTL policy.

    Args:
        user_id: LINE user identifier.
        ttl_seconds: Maximum age of cache entry in seconds.

    Returns:
        Cached location when present and fresh, otherwise None.
    """
    now: float = time.time()
    min_updated_at: float = now - ttl_seconds
    with get_connection() as connection:
        row: dict[str, object] | None = connection.execute(
            """
            SELECT latitude, longitude, updated_at
            FROM line_location_cache
            WHERE user_id = %s AND updated_at >= %s
            """,
            (user_id, min_updated_at),
        ).fetchone()
    if row is None:
        return None
    return CachedUserLocation(
        latitude=float(row["latitude"]),
        longitude=float(row["longitude"]),
        updated_at=float(row["updated_at"]),
    )


def purge_expired_location_cache(ttl_seconds: int) -> int:
    """Delete expired rows from PostgreSQL location cache.

    Args:
        ttl_seconds: Maximum age of cache entry in seconds.

    Returns:
        Number of rows removed.
    """
    min_updated_at: float = time.time() - ttl_seconds
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM line_location_cache WHERE updated_at < %s",
            (min_updated_at,),
        )
        return int(cursor.rowcount)
