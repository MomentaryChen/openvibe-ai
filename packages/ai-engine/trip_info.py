"""Travel-time estimates from straight-line distance (no routing API)."""

from __future__ import annotations

WALKING_SPEED_KMH: float = 5.0
DRIVING_SPEED_KMH: float = 25.0


def estimate_walking_time_minutes(distance_km: float) -> int:
    """Estimate walking duration from straight-line distance.

    Args:
        distance_km: Great-circle distance in kilometers.

    Returns:
        Rounded walking minutes, at least 1.
    """
    if distance_km <= 0:
        return 1
    minutes: float = (distance_km / WALKING_SPEED_KMH) * 60.0
    return max(1, round(minutes))


def estimate_driving_time_minutes(distance_km: float) -> int:
    """Estimate urban driving duration from straight-line distance.

    Args:
        distance_km: Great-circle distance in kilometers.

    Returns:
        Rounded driving minutes, at least 1.
    """
    if distance_km <= 0:
        return 1
    minutes: float = (distance_km / DRIVING_SPEED_KMH) * 60.0
    return max(1, round(minutes))
