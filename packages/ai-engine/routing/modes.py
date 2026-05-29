"""Routing mode configuration."""

from __future__ import annotations

import os

from routing.google_maps import SUPPORTED_MODES

DEFAULT_MODES: tuple[str, ...] = ("walking", "driving")


def get_configured_travel_modes() -> list[str]:
    """Return travel modes to request from Google (subset of supported modes).

    Set GOOGLE_MAPS_ROUTING_MODES=walking or walking,driving to control cost.
    Using only one mode halves Distance Matrix HTTP calls per recommendation.
    """
    raw: str = os.getenv("GOOGLE_MAPS_ROUTING_MODES", "walking,driving").strip()
    if not raw:
        return list(DEFAULT_MODES)

    modes: list[str] = []
    for part in raw.split(","):
        mode: str = part.strip().lower()
        if mode in SUPPORTED_MODES and mode not in modes:
            modes.append(mode)
    if modes:
        return modes
    return list(DEFAULT_MODES)
