"""Short-lived in-memory cache for Google routing legs."""

from __future__ import annotations

import logging
import os
import threading
import time
from routing.models import TravelLegMetrics

_lock: threading.Lock = threading.Lock()
_entries: dict[str, tuple[float, list[TravelLegMetrics | None]]] = {}


def get_cache_ttl_seconds() -> int:
    """Return TTL for cached routing legs."""
    raw: str = os.getenv("GOOGLE_MAPS_ROUTE_CACHE_TTL_SECONDS", "86400").strip()
    try:
        parsed: int = int(raw)
    except ValueError:
        return 86400
    return max(parsed, 60)


def _round_coord(value: float) -> float:
    """Round coordinates to ~100m precision for cache reuse."""
    return round(value, 3)


def build_cache_key(
    origin_lat: float,
    origin_lng: float,
    destinations: list[tuple[float, float]],
    mode: str,
) -> str:
    """Build a stable cache key for a routing request."""
    origin_part: str = f"{_round_coord(origin_lat)},{_round_coord(origin_lng)}"
    dest_part: str = "|".join(
        f"{_round_coord(lat)},{_round_coord(lng)}" for lat, lng in destinations
    )
    return f"{mode}:{origin_part}:{dest_part}"


def get_cached_legs(cache_key: str) -> list[TravelLegMetrics | None] | None:
    """Return cached legs when present and not expired."""
    now: float = time.time()
    with _lock:
        entry: tuple[float, list[TravelLegMetrics | None]] | None = _entries.get(cache_key)
        if entry is None:
            return None
        expires_at, legs = entry
        if now >= expires_at:
            _entries.pop(cache_key, None)
            return None
        return legs


def set_cached_legs(cache_key: str, legs: list[TravelLegMetrics | None]) -> None:
    """Store routing legs until TTL expires."""
    expires_at: float = time.time() + float(get_cache_ttl_seconds())
    with _lock:
        _entries[cache_key] = (expires_at, legs)
        if len(_entries) > 500:
            _evict_expired_locked(now=time.time())


def _evict_expired_locked(now: float) -> None:
    """Remove expired cache entries when the cache grows large."""
    expired_keys: list[str] = [
        key for key, (expires_at, _) in _entries.items() if now >= expires_at
    ]
    for key in expired_keys:
        _entries.pop(key, None)
