"""Routing service: provider selection and recommendation enrichment."""

from __future__ import annotations

import logging
import os
from typing import Any

from routing.google_maps import GoogleMapsRoutingProvider
from routing.leg_cache import build_cache_key, get_cached_legs, set_cached_legs
from routing.modes import get_configured_travel_modes
from routing.models import TravelLegMetrics
from routing.quota import can_consume, consume, get_quota_snapshot, log_quota_exceeded

logger: logging.Logger = logging.getLogger("openvibe-ai.routing")


def is_google_maps_api_key_configured() -> bool:
    """Return True when a non-placeholder Google Maps API key is set."""
    raw: str | None = os.getenv("GOOGLE_MAPS_API_KEY")
    if not raw:
        return False
    lowered: str = raw.strip().lower()
    if not lowered or lowered.startswith("your_"):
        return False
    if "api_key" in lowered or lowered == "change-me":
        return False
    return True


def is_google_routing_enabled() -> bool:
    """Return whether Google routing should be attempted."""
    from third_party_limits import is_google_routing_enabled as limits_enabled

    if not limits_enabled():
        return False
    return is_google_maps_api_key_configured()


def build_google_routing_provider() -> GoogleMapsRoutingProvider | None:
    """Construct Google routing provider when configured."""
    if not is_google_routing_enabled():
        return None
    api_key: str = os.getenv("GOOGLE_MAPS_API_KEY", "").strip()
    timeout_raw: str = os.getenv("GOOGLE_MAPS_ROUTING_TIMEOUT_SECONDS", "5").strip()
    try:
        timeout_seconds: float = float(timeout_raw)
    except ValueError:
        timeout_seconds = 5.0
    return GoogleMapsRoutingProvider(api_key=api_key, timeout_seconds=timeout_seconds)


async def _fetch_legs_for_mode(
    provider: GoogleMapsRoutingProvider,
    origin_lat: float,
    origin_lng: float,
    destinations: list[tuple[float, float]],
    mode: str,
) -> list[TravelLegMetrics | None]:
    """Fetch legs with cache and quota guards.

    Args:
        provider: Google routing provider instance.
        origin_lat: User latitude.
        origin_lng: User longitude.
        destinations: POI coordinates for this recommendation batch.
        mode: Google travel mode.

    Returns:
        Travel metrics per destination, or None entries when unavailable.
    """
    if not destinations:
        return []

    element_count: int = len(destinations)
    cache_key: str = build_cache_key(origin_lat, origin_lng, destinations, mode)
    cached_legs: list[TravelLegMetrics | None] | None = get_cached_legs(cache_key)
    if cached_legs is not None:
        logger.debug("Google routing cache hit mode=%s elements=%d", mode, element_count)
        return cached_legs

    if not can_consume(requests=1, elements=element_count):
        log_quota_exceeded(requests=1, elements=element_count)
        return [None] * element_count

    legs: list[TravelLegMetrics | None] = await provider.get_travel_legs(
        origin_lat=origin_lat,
        origin_lng=origin_lng,
        destinations=destinations,
        mode=mode,
    )

    if any(leg is not None for leg in legs):
        consume(requests=1, elements=element_count)
        set_cached_legs(cache_key, legs)
    return legs


async def enrich_recommendations_with_travel(
    items: list[Any],
    user_lat: float,
    user_lng: float,
) -> list[Any]:
    """Overlay Google road distance/duration on recommendations when available.

    Args:
        items: Recommendation items (may already include straight-line estimates).
        user_lat: User latitude for routing origin.
        user_lng: User longitude for routing origin.

    Returns:
        Items updated with Google metrics when the API succeeds; otherwise unchanged.
    """
    provider = build_google_routing_provider()
    if provider is None:
        return items

    indexed_destinations: list[tuple[int, float, float]] = []
    for index, item in enumerate(items):
        if item.latitude is None or item.longitude is None:
            continue
        indexed_destinations.append((index, item.latitude, item.longitude))

    if not indexed_destinations:
        return items

    destinations: list[tuple[float, float]] = [
        (lat, lng) for _, lat, lng in indexed_destinations
    ]
    travel_modes: list[str] = get_configured_travel_modes()

    legs_by_mode: dict[str, list[TravelLegMetrics | None]] = {}
    for mode in travel_modes:
        legs_by_mode[mode] = await _fetch_legs_for_mode(
            provider=provider,
            origin_lat=user_lat,
            origin_lng=user_lng,
            destinations=destinations,
            mode=mode,
        )

    walking_legs: list[TravelLegMetrics | None] = legs_by_mode.get("walking", [])
    driving_legs: list[TravelLegMetrics | None] = legs_by_mode.get("driving", [])

    updated: list[Any] = list(items)
    google_success_count: int = 0

    for leg_index, (item_index, _, _) in enumerate(indexed_destinations):
        walking: TravelLegMetrics | None = (
            walking_legs[leg_index] if leg_index < len(walking_legs) else None
        )
        driving: TravelLegMetrics | None = (
            driving_legs[leg_index] if leg_index < len(driving_legs) else None
        )
        if walking is None and driving is None:
            continue

        source_item = updated[item_index]
        distance_km: float | None = None
        if driving is not None:
            distance_km = driving.distance_km
        elif walking is not None:
            distance_km = walking.distance_km
        walking_minutes: int | None = (
            walking.duration_minutes if walking is not None else source_item.walking_time_minutes
        )
        driving_minutes: int | None = (
            driving.duration_minutes if driving is not None else source_item.driving_time_minutes
        )

        updated[item_index] = source_item.model_copy(
            update={
                "distance_km": distance_km,
                "walking_time_minutes": walking_minutes,
                "driving_time_minutes": driving_minutes,
                "distance_source": "google",
                "distance_text": (
                    (driving.distance_text if driving else None)
                    or (walking.distance_text if walking else None)
                ),
                "walking_duration_text": walking.duration_text if walking else None,
                "driving_duration_text": driving.duration_text if driving else None,
            }
        )
        google_success_count += 1

    if google_success_count:
        snapshot = get_quota_snapshot()
        logger.info(
            (
                "Google routing applied legs=%d/%d origin=(%.4f,%.4f) "
                "quota_daily_elements=%d/%d quota_monthly_elements=%d/%d"
            ),
            google_success_count,
            len(indexed_destinations),
            user_lat,
            user_lng,
            snapshot.daily_elements,
            snapshot.daily_element_limit,
            snapshot.monthly_elements,
            snapshot.monthly_element_limit,
        )
    else:
        logger.warning("Google routing returned no usable legs; keeping fallback metrics.")

    return updated
