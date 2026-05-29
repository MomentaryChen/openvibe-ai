"""Geospatial utilities for POI distance filtering."""

from __future__ import annotations

import json
import math
from typing import Any

import psycopg

from db import get_connection

EARTH_RADIUS_KM: float = 6371.0


def haversine_distance_km(
    lat1: float,
    lng1: float,
    lat2: float,
    lng2: float,
) -> float:
    """Calculate great-circle distance between two coordinates in kilometers.

    Args:
        lat1: Latitude of point A in decimal degrees.
        lng1: Longitude of point A in decimal degrees.
        lat2: Latitude of point B in decimal degrees.
        lng2: Longitude of point B in decimal degrees.

    Returns:
        Distance between the two points in kilometers.
    """
    lat1_rad: float = math.radians(lat1)
    lng1_rad: float = math.radians(lng1)
    lat2_rad: float = math.radians(lat2)
    lng2_rad: float = math.radians(lng2)

    delta_lat: float = lat2_rad - lat1_rad
    delta_lng: float = lng2_rad - lng1_rad

    a_value: float = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lng / 2) ** 2
    )
    c_value: float = 2 * math.atan2(math.sqrt(a_value), math.sqrt(1 - a_value))
    return EARTH_RADIUS_KM * c_value


def get_nearby_pois(
    user_lat: float,
    user_lng: float,
    pois: list[dict[str, Any]],
    max_distance_km: float = 5.0,
) -> list[dict[str, Any]]:
    """Filter POIs that are within the given distance from user location.

    Args:
        user_lat: User latitude in decimal degrees.
        user_lng: User longitude in decimal degrees.
        pois: Full POI list containing latitude and longitude fields.
        max_distance_km: Distance threshold in kilometers.

    Returns:
        List of POI dictionaries within the distance threshold. Each item includes
        an additional `distance_km` field rounded to two decimals.
    """
    nearby_pois: list[dict[str, Any]] = []
    for poi in pois:
        poi_lat: float = float(poi["latitude"])
        poi_lng: float = float(poi["longitude"])
        distance_km: float = haversine_distance_km(
            user_lat,
            user_lng,
            poi_lat,
            poi_lng,
        )
        if distance_km <= max_distance_km:
            poi_with_distance: dict[str, Any] = dict(poi)
            poi_with_distance["distance_km"] = round(distance_km, 2)
            nearby_pois.append(poi_with_distance)

    nearby_pois.sort(key=lambda item: float(item["distance_km"]))
    return nearby_pois


def fetch_nearby_pois_from_db(
    user_lat: float,
    user_lng: float,
    max_distance_km: float = 5.0,
) -> list[dict[str, Any]]:
    """Fetch nearby POIs from PostgreSQL using bbox prefilter + haversine refinement.

    Args:
        user_lat: User latitude in decimal degrees.
        user_lng: User longitude in decimal degrees.
        max_distance_km: Distance threshold in kilometers.

    Returns:
        Sorted nearby POI dictionaries with parsed vibe tags and `distance_km`.
    """
    lat_delta: float = max_distance_km / 111.0
    cos_lat: float = max(math.cos(math.radians(user_lat)), 0.000001)
    lng_delta: float = max_distance_km / (111.0 * cos_lat)

    min_lat: float = user_lat - lat_delta
    max_lat: float = user_lat + lat_delta
    min_lng: float = user_lng - lng_delta
    max_lng: float = user_lng + lng_delta

    rows: list[dict[str, Any]] = []
    try:
        with get_connection() as connection:
            cursor = connection.execute(
                """
                SELECT
                    id,
                    name,
                    type,
                    latitude,
                    longitude,
                    vibe_tags,
                    description
                FROM pois
                WHERE is_active = TRUE
                  AND latitude BETWEEN %s AND %s
                  AND longitude BETWEEN %s AND %s
                """,
                (min_lat, max_lat, min_lng, max_lng),
            )
            for row in cursor.fetchall():
                rows.append(dict(row))
    except psycopg.Error:
        return []

    nearby: list[dict[str, Any]] = []
    for poi in rows:
        distance_km: float = haversine_distance_km(
            user_lat,
            user_lng,
            float(poi["latitude"]),
            float(poi["longitude"]),
        )
        if distance_km > max_distance_km:
            continue
        vibe_tags_raw: Any = poi.get("vibe_tags", "[]")
        if isinstance(vibe_tags_raw, str):
            try:
                poi["vibe_tags"] = json.loads(vibe_tags_raw)
            except json.JSONDecodeError:
                poi["vibe_tags"] = []
        poi["distance_km"] = round(distance_km, 2)
        nearby.append(poi)

    nearby.sort(key=lambda item: float(item["distance_km"]))
    return nearby
