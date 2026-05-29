"""Google Maps Distance Matrix API adapter."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from routing.base import RoutingProvider
from routing.models import TravelLegMetrics

logger: logging.Logger = logging.getLogger("openvibe-ai.routing.google")

GOOGLE_DISTANCE_MATRIX_URL: str = (
    "https://maps.googleapis.com/maps/api/distancematrix/json"
)
SUPPORTED_MODES: frozenset[str] = frozenset({"walking", "driving", "bicycling", "transit"})


class GoogleMapsRoutingProvider(RoutingProvider):
    """Fetch road distance and duration via Google Distance Matrix API."""

    def __init__(self, api_key: str, timeout_seconds: float = 5.0) -> None:
        """Initialize provider with API credentials.

        Args:
            api_key: Google Maps Platform API key with Distance Matrix enabled.
            timeout_seconds: HTTP timeout for upstream requests.
        """
        self._api_key: str = api_key
        self._timeout_seconds: float = timeout_seconds

    async def get_travel_legs(
        self,
        origin_lat: float,
        origin_lng: float,
        destinations: list[tuple[float, float]],
        mode: str,
    ) -> list[TravelLegMetrics | None]:
        """Call Distance Matrix for one origin and multiple destinations.

        Args:
            origin_lat: Origin latitude in decimal degrees.
            origin_lng: Origin longitude in decimal degrees.
            destinations: Destination coordinates.
            mode: Google travel mode (walking, driving, etc.).

        Returns:
            Parsed metrics per destination, or None when a leg is unavailable.
        """
        if not destinations:
            return []
        if mode not in SUPPORTED_MODES:
            raise ValueError(f"Unsupported Google travel mode: {mode}")

        origin: str = f"{origin_lat},{origin_lng}"
        destination_param: str = "|".join(
            f"{lat},{lng}" for lat, lng in destinations
        )
        params: dict[str, str] = {
            "origins": origin,
            "destinations": destination_param,
            "mode": mode,
            "language": "zh-TW",
            "units": "metric",
            "key": self._api_key,
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
                response = await client.get(GOOGLE_DISTANCE_MATRIX_URL, params=params)
                response.raise_for_status()
                payload: dict[str, Any] = response.json()
        except Exception:
            logger.exception("Google Distance Matrix request failed mode=%s", mode)
            return [None] * len(destinations)

        if payload.get("status") != "OK":
            logger.warning(
                "Google Distance Matrix top-level status=%s error=%s",
                payload.get("status"),
                payload.get("error_message"),
            )
            return [None] * len(destinations)

        rows: list[dict[str, Any]] = payload.get("rows") or []
        if not rows:
            return [None] * len(destinations)

        elements: list[dict[str, Any]] = rows[0].get("elements") or []
        results: list[TravelLegMetrics | None] = []
        for element in elements:
            if element.get("status") != "OK":
                results.append(None)
                continue
            distance_block: dict[str, Any] = element.get("distance") or {}
            duration_block: dict[str, Any] = element.get("duration") or {}
            distance_meters: int | None = distance_block.get("value")
            duration_seconds: int | None = duration_block.get("value")
            if distance_meters is None or duration_seconds is None:
                results.append(None)
                continue
            distance_km: float = round(distance_meters / 1000.0, 2)
            duration_minutes: int = max(1, round(duration_seconds / 60.0))
            results.append(
                TravelLegMetrics(
                    distance_km=distance_km,
                    duration_minutes=duration_minutes,
                    distance_text=str(distance_block.get("text", "")),
                    duration_text=str(duration_block.get("text", "")),
                )
            )

        if len(results) < len(destinations):
            results.extend([None] * (len(destinations) - len(results)))
        return results[: len(destinations)]
