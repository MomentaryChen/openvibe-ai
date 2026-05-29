"""Shared models for routing providers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

DistanceSource = Literal["google", "straight_line"]


@dataclass(frozen=True)
class TravelLegMetrics:
    """Road-network distance and duration for one origin-destination pair."""

    distance_km: float
    duration_minutes: int
    distance_text: str
    duration_text: str
