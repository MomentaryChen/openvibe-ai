"""Google Distance Matrix quota helpers (delegates to third_party_limits)."""

from __future__ import annotations

from dataclasses import dataclass

from third_party_limits import (
    can_consume_google,
    consume_google,
    get_google_daily_element_limit,
    get_google_daily_request_limit,
    get_google_monthly_element_limit,
    get_limits_snapshot,
    log_google_quota_exceeded,
)


@dataclass
class QuotaSnapshot:
    """Current quota consumption counters for observability."""

    day_key: str
    month_key: str
    daily_requests: int
    daily_elements: int
    monthly_elements: int
    daily_request_limit: int
    daily_element_limit: int
    monthly_element_limit: int


def get_daily_request_limit() -> int:
    """Maximum Distance Matrix HTTP requests allowed per UTC day."""
    return get_google_daily_request_limit()


def get_daily_element_limit() -> int:
    """Maximum billable matrix elements allowed per UTC day."""
    return get_google_daily_element_limit()


def get_monthly_element_limit() -> int:
    """Maximum billable matrix elements allowed per UTC month."""
    return get_google_monthly_element_limit()


def get_quota_snapshot() -> QuotaSnapshot:
    """Return current quota usage and configured limits."""
    raw: dict[str, object] = get_limits_snapshot()["google_maps"]
    usage: dict[str, object] = raw["usage"]  # type: ignore[index]
    return QuotaSnapshot(
        day_key=str(usage["day_key"]),
        month_key=str(usage["month_key"]),
        daily_requests=int(usage["daily_requests"]),
        daily_elements=int(usage["daily_elements"]),
        monthly_elements=int(usage["monthly_elements"]),
        daily_request_limit=int(raw["daily_request_limit"]),
        daily_element_limit=int(raw["daily_element_limit"]),
        monthly_element_limit=int(raw["monthly_element_limit"]),
    )


def can_consume(requests: int, elements: int) -> bool:
    """Return True if the proposed usage fits within remaining quota."""
    return can_consume_google(requests, elements)


def consume(requests: int, elements: int) -> None:
    """Record successful Distance Matrix usage."""
    consume_google(requests, elements)


def log_quota_exceeded(requests: int, elements: int) -> None:
    """Log a warning when routing is skipped due to quota limits."""
    log_google_quota_exceeded(requests, elements)
