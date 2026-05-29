"""Persistence for recommendation request audit logs."""

from __future__ import annotations

import json
import time
from typing import Any

from db import get_connection

ERROR_MESSAGE_MAX_LEN: int = 500
ALLOWED_SOURCES: frozenset[str] = frozenset({"web", "line", "admin_debug", "api"})
ALLOWED_STATUSES: frozenset[str] = frozenset({"success", "cached", "failed"})


def ensure_recommendation_logs_schema() -> None:
    """Create recommendation_logs table and indexes when missing."""
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS recommendation_logs (
                id SERIAL PRIMARY KEY,
                created_at DOUBLE PRECISION NOT NULL,
                source TEXT NOT NULL DEFAULT 'api',
                status TEXT NOT NULL,
                category TEXT NOT NULL,
                mood_vibe TEXT NOT NULL,
                latitude DOUBLE PRECISION NOT NULL,
                longitude DOUBLE PRECISION NOT NULL,
                weather TEXT,
                provider_requested TEXT NOT NULL,
                provider_used TEXT,
                cached BOOLEAN NOT NULL DEFAULT FALSE,
                execution_time_ms INTEGER,
                item_count INTEGER NOT NULL DEFAULT 0,
                error_message TEXT,
                recommendations_json TEXT
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_recommendation_logs_created_at
            ON recommendation_logs (created_at DESC)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_recommendation_logs_status
            ON recommendation_logs (status)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_recommendation_logs_source
            ON recommendation_logs (source)
            """
        )
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_recommendation_logs_category
            ON recommendation_logs (category)
            """
        )


def _truncate_error(message: str | None) -> str | None:
    """Truncate error text for storage."""
    if message is None:
        return None
    trimmed: str = message.strip()
    if not trimmed:
        return None
    if len(trimmed) <= ERROR_MESSAGE_MAX_LEN:
        return trimmed
    return trimmed[: ERROR_MESSAGE_MAX_LEN - 3] + "..."


def insert_recommendation_log(
    *,
    source: str,
    status: str,
    category: str,
    mood_vibe: str,
    latitude: float,
    longitude: float,
    weather: str | None,
    provider_requested: str,
    provider_used: str | None = None,
    cached: bool = False,
    execution_time_ms: int | None = None,
    item_count: int = 0,
    error_message: str | None = None,
    recommendations: list[dict[str, Any]] | None = None,
) -> int:
    """Insert one recommendation log row.

    Args:
        source: Client source label (web, line, admin_debug, api).
        status: Outcome status (success, cached, failed).
        category: Recommendation category.
        mood_vibe: User mood or intent text.
        latitude: Request latitude.
        longitude: Request longitude.
        weather: Weather context when provided.
        provider_requested: Provider requested by client.
        provider_used: Provider that produced the response.
        cached: Whether semantic cache was used.
        execution_time_ms: End-to-end latency in milliseconds.
        item_count: Number of recommendations returned.
        error_message: Failure summary when status is failed.
        recommendations: Optional compact recommendation payloads.

    Returns:
        New log row id.
    """
    normalized_source: str = source if source in ALLOWED_SOURCES else "api"
    normalized_status: str = status if status in ALLOWED_STATUSES else "failed"
    recommendations_json: str | None = None
    if recommendations:
        recommendations_json = json.dumps(recommendations, ensure_ascii=False)

    with get_connection() as connection:
        row: dict[str, object] | None = connection.execute(
            """
            INSERT INTO recommendation_logs (
                created_at,
                source,
                status,
                category,
                mood_vibe,
                latitude,
                longitude,
                weather,
                provider_requested,
                provider_used,
                cached,
                execution_time_ms,
                item_count,
                error_message,
                recommendations_json
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                time.time(),
                normalized_source,
                normalized_status,
                category,
                mood_vibe,
                latitude,
                longitude,
                weather,
                provider_requested,
                provider_used,
                cached,
                execution_time_ms,
                item_count,
                _truncate_error(error_message),
                recommendations_json,
            ),
        ).fetchone()
    if row is None:
        raise RuntimeError("Failed to insert recommendation log.")
    return int(row["id"])


def list_recommendation_logs(
    *,
    limit: int = 50,
    offset: int = 0,
    status: str | None = None,
    category: str | None = None,
    source: str | None = None,
) -> dict[str, Any]:
    """List recommendation logs with optional filters.

    Args:
        limit: Page size.
        offset: Pagination offset.
        status: Optional status filter.
        category: Optional category filter.
        source: Optional source filter.

    Returns:
        Dictionary with items and total count.
    """
    conditions: list[str] = []
    params: list[Any] = []
    if status:
        conditions.append("status = %s")
        params.append(status)
    if category:
        conditions.append("category = %s")
        params.append(category)
    if source:
        conditions.append("source = %s")
        params.append(source)
    where_clause: str = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    with get_connection() as connection:
        total_row: dict[str, object] | None = connection.execute(
            f"SELECT COUNT(*) AS total FROM recommendation_logs {where_clause}",
            tuple(params),
        ).fetchone()
        rows = connection.execute(
            f"""
            SELECT
                id,
                created_at,
                source,
                status,
                category,
                mood_vibe,
                latitude,
                longitude,
                weather,
                provider_requested,
                provider_used,
                cached,
                execution_time_ms,
                item_count,
                error_message
            FROM recommendation_logs
            {where_clause}
            ORDER BY id DESC
            LIMIT %s OFFSET %s
            """,
            tuple([*params, limit, offset]),
        ).fetchall()

    total: int = int(total_row["total"]) if total_row else 0
    return {"items": [dict(row) for row in rows], "total": total}


def get_recommendation_log_by_id(log_id: int) -> dict[str, Any] | None:
    """Return one recommendation log including recommendations JSON."""
    with get_connection() as connection:
        row: dict[str, object] | None = connection.execute(
            """
            SELECT
                id,
                created_at,
                source,
                status,
                category,
                mood_vibe,
                latitude,
                longitude,
                weather,
                provider_requested,
                provider_used,
                cached,
                execution_time_ms,
                item_count,
                error_message,
                recommendations_json
            FROM recommendation_logs
            WHERE id = %s
            """,
            (log_id,),
        ).fetchone()
    return dict(row) if row else None
