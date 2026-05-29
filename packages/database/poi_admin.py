"""Admin POI queries and mutations."""

from __future__ import annotations

import json
import time
from typing import Any

from db import get_connection


def _parse_poi_row(row: dict[str, Any]) -> dict[str, Any]:
    """Normalize one POI row for API responses."""
    poi: dict[str, Any] = dict(row)
    vibe_raw: Any = poi.get("vibe_tags", "[]")
    if isinstance(vibe_raw, str):
        try:
            poi["vibe_tags"] = json.loads(vibe_raw)
        except json.JSONDecodeError:
            poi["vibe_tags"] = []
    if "is_active" not in poi:
        poi["is_active"] = True
    return poi


def count_pois_by_type() -> dict[str, int]:
    """Count active POIs grouped by type."""
    with get_connection() as connection:
        cursor = connection.execute(
            """
            SELECT type, COUNT(*) AS count
            FROM pois
            WHERE is_active = TRUE
            GROUP BY type
            """
        )
        return {str(row["type"]): int(row["count"]) for row in cursor.fetchall()}


def count_active_pois() -> int:
    """Return total active POI count."""
    with get_connection() as connection:
        row: dict[str, object] | None = connection.execute(
            "SELECT COUNT(*) AS count FROM pois WHERE is_active = TRUE"
        ).fetchone()
    return int(row["count"]) if row is not None else 0


def list_pois(
    *,
    page: int = 1,
    page_size: int = 20,
    poi_type: str | None = None,
    keyword: str | None = None,
    min_lat: float | None = None,
    max_lat: float | None = None,
    min_lng: float | None = None,
    max_lng: float | None = None,
    include_inactive: bool = False,
) -> tuple[list[dict[str, Any]], int]:
    """List POIs with filters and pagination.

    Returns:
        Tuple of POI list and total matching count.
    """
    conditions: list[str] = []
    params: list[Any] = []

    if not include_inactive:
        conditions.append("is_active = TRUE")
    if poi_type:
        conditions.append("type = %s")
        params.append(poi_type)
    if keyword:
        conditions.append("(name ILIKE %s OR description ILIKE %s)")
        pattern: str = f"%{keyword}%"
        params.extend([pattern, pattern])
    if min_lat is not None and max_lat is not None:
        conditions.append("latitude BETWEEN %s AND %s")
        params.extend([min_lat, max_lat])
    if min_lng is not None and max_lng is not None:
        conditions.append("longitude BETWEEN %s AND %s")
        params.extend([min_lng, max_lng])

    where_clause: str = ""
    if conditions:
        where_clause = "WHERE " + " AND ".join(conditions)

    offset: int = max(page - 1, 0) * page_size
    with get_connection() as connection:
        total_row: dict[str, object] | None = connection.execute(
            f"SELECT COUNT(*) AS count FROM pois {where_clause}",
            params,
        ).fetchone()
        total: int = int(total_row["count"]) if total_row is not None else 0
        cursor = connection.execute(
            f"""
            SELECT
                id,
                name,
                type,
                latitude,
                longitude,
                vibe_tags,
                description,
                is_active
            FROM pois
            {where_clause}
            ORDER BY id ASC
            LIMIT %s OFFSET %s
            """,
            [*params, page_size, offset],
        )
        items: list[dict[str, Any]] = [_parse_poi_row(dict(row)) for row in cursor.fetchall()]
    return items, total


def get_poi_by_id(poi_id: int) -> dict[str, Any] | None:
    """Return one POI by id."""
    with get_connection() as connection:
        row: dict[str, object] | None = connection.execute(
            """
            SELECT
                id,
                name,
                type,
                latitude,
                longitude,
                vibe_tags,
                description,
                is_active
            FROM pois
            WHERE id = %s
            """,
            (poi_id,),
        ).fetchone()
    return _parse_poi_row(dict(row)) if row is not None else None


def get_next_poi_id() -> int:
    """Return next available POI id."""
    with get_connection() as connection:
        row: dict[str, object] | None = connection.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 AS next_id FROM pois"
        ).fetchone()
    return int(row["next_id"]) if row is not None else 1


def write_poi_audit(
    poi_id: int | None,
    action: str,
    actor: str,
    diff: dict[str, Any],
) -> None:
    """Append one POI audit log entry."""
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO poi_audit_log (poi_id, action, actor, diff_json, created_at)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (poi_id, action, actor, json.dumps(diff, ensure_ascii=False), time.time()),
        )


def create_poi(
    *,
    name: str,
    poi_type: str,
    latitude: float,
    longitude: float,
    vibe_tags: list[str],
    description: str,
    actor: str,
) -> dict[str, Any]:
    """Insert a new POI."""
    poi_id: int = get_next_poi_id()
    vibe_tags_json: str = json.dumps(vibe_tags, ensure_ascii=False)
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO pois (
                id, name, type, latitude, longitude, vibe_tags, description, is_active
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
            """,
            (poi_id, name, poi_type, latitude, longitude, vibe_tags_json, description),
        )
    created: dict[str, Any] | None = get_poi_by_id(poi_id)
    if created is None:
        raise RuntimeError("Failed to load created POI.")
    write_poi_audit(poi_id, "create", actor, {"after": created})
    return created


def update_poi(
    poi_id: int,
    *,
    name: str | None = None,
    poi_type: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    vibe_tags: list[str] | None = None,
    description: str | None = None,
    is_active: bool | None = None,
    actor: str,
) -> dict[str, Any] | None:
    """Update an existing POI."""
    before: dict[str, Any] | None = get_poi_by_id(poi_id)
    if before is None:
        return None

    updates: dict[str, Any] = {}
    if name is not None:
        updates["name"] = name
    if poi_type is not None:
        updates["type"] = poi_type
    if latitude is not None:
        updates["latitude"] = latitude
    if longitude is not None:
        updates["longitude"] = longitude
    if vibe_tags is not None:
        updates["vibe_tags"] = json.dumps(vibe_tags, ensure_ascii=False)
    if description is not None:
        updates["description"] = description
    if is_active is not None:
        updates["is_active"] = is_active

    if not updates:
        return before

    set_clause: str = ", ".join(f"{column} = %s" for column in updates)
    params: list[Any] = list(updates.values()) + [poi_id]
    with get_connection() as connection:
        connection.execute(
            f"UPDATE pois SET {set_clause} WHERE id = %s",
            params,
        )
    after: dict[str, Any] | None = get_poi_by_id(poi_id)
    write_poi_audit(poi_id, "update", actor, {"before": before, "after": after})
    return after


def soft_delete_poi(poi_id: int, actor: str) -> dict[str, Any] | None:
    """Soft-delete a POI by setting is_active to false."""
    return update_poi(poi_id, is_active=False, actor=actor)
