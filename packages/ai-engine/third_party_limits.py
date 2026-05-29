"""Runtime third-party API limits backed by PostgreSQL (admin-managed)."""

from __future__ import annotations

import logging
import sys
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger: logging.Logger = logging.getLogger("openvibe-ai.third_party_limits")

_lock: threading.Lock = threading.Lock()

DATABASE_DIR: Path = Path(__file__).resolve().parents[1] / "database"
if str(DATABASE_DIR) not in sys.path:
    sys.path.append(str(DATABASE_DIR))

from third_party_limits_store import (  # noqa: E402
    LimitsConfigRow,
    UsageState,
    config_to_api_dict,
    increment_google_usage,
    increment_llm_usage,
    load_config,
    load_usage,
    save_config,
)

LLM_PROVIDERS: tuple[str, ...] = ("gemini", "openai", "claude")


@dataclass
class GoogleMapsLimits:
    """Google Distance Matrix quota knobs."""

    routing_enabled: bool = True
    daily_request_limit: int = 80
    daily_element_limit: int = 240
    monthly_element_limit: int = 4000


@dataclass
class LlmLimits:
    """Per-provider daily LLM invocation caps (0 = block all calls)."""

    gemini_daily_calls: int = 500
    openai_daily_calls: int = 500
    claude_daily_calls: int = 500


@dataclass
class ThirdPartyLimitsConfig:
    """In-memory limit configuration mirror."""

    google_maps: GoogleMapsLimits
    llm: LlmLimits


_config: ThirdPartyLimitsConfig | None = None
_usage: UsageState | None = None
_day_key: str = ""
_month_key: str = ""


def _utc_day_key() -> str:
    """Return UTC date key for daily quota windows."""
    from datetime import date

    return date.today().isoformat()


def _utc_month_key() -> str:
    """Return UTC year-month key for monthly quota windows."""
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).strftime("%Y-%m")


def _row_to_config(row: LimitsConfigRow) -> ThirdPartyLimitsConfig:
    """Map a database config row to the in-memory dataclass."""
    return ThirdPartyLimitsConfig(
        google_maps=GoogleMapsLimits(
            routing_enabled=row.routing_enabled,
            daily_request_limit=row.google_daily_request_limit,
            daily_element_limit=row.google_daily_element_limit,
            monthly_element_limit=row.google_monthly_element_limit,
        ),
        llm=LlmLimits(
            gemini_daily_calls=row.llm_gemini_daily_calls,
            openai_daily_calls=row.llm_openai_daily_calls,
            claude_daily_calls=row.llm_claude_daily_calls,
        ),
    )


def _sync_usage_from_db() -> None:
    """Reload usage counters for the current UTC windows from PostgreSQL."""
    global _usage, _day_key, _month_key
    _day_key = _utc_day_key()
    _month_key = _utc_month_key()
    _usage = load_usage(_day_key, _month_key)


def _roll_windows_locked() -> None:
    """Reload usage when the UTC day or month changes."""
    today: str = _utc_day_key()
    this_month: str = _utc_month_key()
    if _usage is None or _usage.day_key != today or _usage.month_key != this_month:
        _sync_usage_from_db()


def init_third_party_limits() -> None:
    """Load limits and usage from PostgreSQL (seed defaults on first run)."""
    global _config
    with _lock:
        row: LimitsConfigRow = load_config()
        _config = _row_to_config(row)
        _sync_usage_from_db()
        logger.info("Third-party limits loaded from database.")


def get_config() -> ThirdPartyLimitsConfig:
    """Return a copy of the active limit configuration."""
    with _lock:
        if _config is None:
            init_third_party_limits()
        assert _config is not None
        return ThirdPartyLimitsConfig(
            google_maps=GoogleMapsLimits(
                routing_enabled=_config.google_maps.routing_enabled,
                daily_request_limit=_config.google_maps.daily_request_limit,
                daily_element_limit=_config.google_maps.daily_element_limit,
                monthly_element_limit=_config.google_maps.monthly_element_limit,
            ),
            llm=LlmLimits(
                gemini_daily_calls=_config.llm.gemini_daily_calls,
                openai_daily_calls=_config.llm.openai_daily_calls,
                claude_daily_calls=_config.llm.claude_daily_calls,
            ),
        )


def update_config(
    google_maps: dict[str, Any] | None = None,
    llm: dict[str, Any] | None = None,
) -> ThirdPartyLimitsConfig:
    """Update limits from admin UI and persist to PostgreSQL."""
    global _config
    with _lock:
        current: LimitsConfigRow = load_config()
        gm: dict[str, Any] = google_maps or {}
        llm_payload: dict[str, Any] = llm or {}
        saved: LimitsConfigRow = save_config(
            routing_enabled=(
                bool(gm["routing_enabled"])
                if google_maps is not None and "routing_enabled" in gm
                else None
            ),
            google_daily_request_limit=(
                max(0, int(gm["daily_request_limit"]))
                if google_maps is not None and "daily_request_limit" in gm
                else None
            ),
            google_daily_element_limit=(
                max(0, int(gm["daily_element_limit"]))
                if google_maps is not None and "daily_element_limit" in gm
                else None
            ),
            google_monthly_element_limit=(
                max(0, int(gm["monthly_element_limit"]))
                if google_maps is not None and "monthly_element_limit" in gm
                else None
            ),
            llm_gemini_daily_calls=(
                max(0, int(llm_payload["gemini_daily_calls"]))
                if llm is not None and "gemini_daily_calls" in llm_payload
                else None
            ),
            llm_openai_daily_calls=(
                max(0, int(llm_payload["openai_daily_calls"]))
                if llm is not None and "openai_daily_calls" in llm_payload
                else None
            ),
            llm_claude_daily_calls=(
                max(0, int(llm_payload["claude_daily_calls"]))
                if llm is not None and "claude_daily_calls" in llm_payload
                else None
            ),
        )
        _config = _row_to_config(saved)
        return get_config()


def get_limits_snapshot() -> dict[str, Any]:
    """Return limits plus current usage for admin observability."""
    with _lock:
        if _config is None:
            init_third_party_limits()
        _roll_windows_locked()
        assert _config is not None
        assert _usage is not None
        row: LimitsConfigRow = load_config()
        return config_to_api_dict(row, _usage)


def is_google_routing_enabled() -> bool:
    """Whether Google routing is allowed by admin/database config."""
    with _lock:
        if _config is None:
            init_third_party_limits()
        assert _config is not None
        return _config.google_maps.routing_enabled


def get_google_daily_request_limit() -> int:
    """Maximum Distance Matrix HTTP requests per UTC day."""
    with _lock:
        if _config is None:
            init_third_party_limits()
        assert _config is not None
        return _config.google_maps.daily_request_limit


def get_google_daily_element_limit() -> int:
    """Maximum billable matrix elements per UTC day."""
    with _lock:
        if _config is None:
            init_third_party_limits()
        assert _config is not None
        return _config.google_maps.daily_element_limit


def get_google_monthly_element_limit() -> int:
    """Maximum billable matrix elements per UTC month."""
    with _lock:
        if _config is None:
            init_third_party_limits()
        assert _config is not None
        return _config.google_maps.monthly_element_limit


def can_consume_google(requests: int, elements: int) -> bool:
    """Return True when Google usage fits within configured limits."""
    if requests <= 0 and elements <= 0:
        return True
    with _lock:
        if _config is None:
            init_third_party_limits()
        _roll_windows_locked()
        assert _config is not None
        assert _usage is not None
        limits: GoogleMapsLimits = _config.google_maps
        if (
            limits.daily_request_limit == 0
            or limits.daily_element_limit == 0
            or limits.monthly_element_limit == 0
        ):
            return False
        if _usage.google_daily_requests + requests > limits.daily_request_limit:
            return False
        if _usage.google_daily_elements + elements > limits.daily_element_limit:
            return False
        if _usage.google_monthly_elements + elements > limits.monthly_element_limit:
            return False
        return True


def consume_google(requests: int, elements: int) -> None:
    """Record successful Google Distance Matrix usage in PostgreSQL."""
    if requests <= 0 and elements <= 0:
        return
    global _usage
    with _lock:
        if _config is None:
            init_third_party_limits()
        _roll_windows_locked()
        assert _usage is not None
        _usage = increment_google_usage(
            _usage.day_key,
            _usage.month_key,
            requests,
            elements,
        )


def _llm_daily_limit(provider_name: str) -> int:
    """Resolve configured daily cap for an LLM provider."""
    assert _config is not None
    normalized: str = provider_name.lower()
    if normalized in {"gmini", "gemini"}:
        return _config.llm.gemini_daily_calls
    if normalized == "openai":
        return _config.llm.openai_daily_calls
    if normalized == "claude":
        return _config.llm.claude_daily_calls
    return 0


def can_consume_llm(provider_name: str) -> bool:
    """Return True when the provider still has daily call budget."""
    with _lock:
        if _config is None:
            init_third_party_limits()
        _roll_windows_locked()
        assert _usage is not None
        limit: int = _llm_daily_limit(provider_name)
        if limit == 0:
            return False
        normalized: str = (
            "gemini" if provider_name.lower() in {"gmini", "gemini"} else provider_name.lower()
        )
        if normalized not in _usage.llm_daily_calls:
            return False
        return _usage.llm_daily_calls[normalized] < limit


def consume_llm(provider_name: str) -> None:
    """Record one successful LLM provider invocation in PostgreSQL."""
    global _usage
    with _lock:
        if _config is None:
            init_third_party_limits()
        _roll_windows_locked()
        assert _usage is not None
        _usage = increment_llm_usage(_usage.day_key, provider_name)


def log_google_quota_exceeded(requests: int, elements: int) -> None:
    """Log when Google routing is skipped due to limits."""
    snapshot: dict[str, Any] = get_limits_snapshot()
    usage: dict[str, Any] = snapshot["google_maps"]["usage"]
    limits: dict[str, Any] = snapshot["google_maps"]
    logger.warning(
        (
            "Google routing quota exceeded; using straight-line fallback. "
            "need_requests=%d need_elements=%d daily_requests=%d/%d "
            "daily_elements=%d/%d monthly_elements=%d/%d"
        ),
        requests,
        elements,
        usage["daily_requests"],
        limits["daily_request_limit"],
        usage["daily_elements"],
        limits["daily_element_limit"],
        usage["monthly_elements"],
        limits["monthly_element_limit"],
    )
