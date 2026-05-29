"""Abstract routing provider interface."""

from __future__ import annotations

from abc import ABC, abstractmethod

from routing.models import TravelLegMetrics


class RoutingProvider(ABC):
    """Vendor-agnostic interface for origin-to-destinations travel metrics."""

    @abstractmethod
    async def get_travel_legs(
        self,
        origin_lat: float,
        origin_lng: float,
        destinations: list[tuple[float, float]],
        mode: str,
    ) -> list[TravelLegMetrics | None]:
        """Return travel metrics for each destination in order.

        Args:
            origin_lat: Origin latitude in decimal degrees.
            origin_lng: Origin longitude in decimal degrees.
            destinations: Destination coordinates in the same order as callers expect.
            mode: Travel mode supported by the provider (for example walking, driving).

        Returns:
            A list parallel to destinations; None marks a failed or unavailable leg.
        """
        raise NotImplementedError
