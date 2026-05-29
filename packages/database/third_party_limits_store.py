"""PostgreSQL persistence for third-party API limits and usage counters."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from db import get_connection

CONFIG_ROW_ID: int = 1

DEFAULT_ROUTING_ENABLED: bool = True
DEFAULT_GOOGLE_DAILY_REQUEST_LIMIT: int = 80
DEFAULT_GOOGLE_DAILY_ELEMENT_LIMIT: int = 240
DEFAULT_GOOGLE_MONTHLY_ELEMENT_LIMIT: int = 4000
DEFAULT_LLM_GEMINI_DAILY_CALLS: int = 500
DEFAULT_LLM_OPENAI_DAILY_CALLS: int = 500
DEFAULT_LLM_CLAUDE_DAILY_CALLS: int = 500

LLM_PROVIDERS: tuple[str, ...] = ("gemini", "openai", "claude")


@dataclass
class LimitsConfigRow:
    """Third-party limit configuration stored in PostgreSQL."""

    routing_enabled: bool
    google_daily_request_limit: int
    google_daily_element_limit: int
    google_monthly_element_limit: int
    llm_gemini_daily_calls: int
    llm_openai_daily_calls: int
    llm_claude_daily_calls: int


@dataclass
class UsageState:
    """Aggregated usage counters for the current UTC windows."""

    day_key: str
    month_key: str
    google_daily_requests: int
    google_daily_elements: int
    google_monthly_elements: int
    llm_daily_calls: dict[str, int]


def ensure_schema() -> None:
    """Create third-party limits tables when missing (called from init_database)."""
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS third_party_limits_config (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                routing_enabled BOOLEAN NOT NULL DEFAULT TRUE,
                google_daily_request_limit INTEGER NOT NULL DEFAULT 80,
                google_daily_element_limit INTEGER NOT NULL DEFAULT 240,
                google_monthly_element_limit INTEGER NOT NULL DEFAULT 4000,
                llm_gemini_daily_calls INTEGER NOT NULL DEFAULT 500,
                llm_openai_daily_calls INTEGER NOT NULL DEFAULT 500,
                llm_claude_daily_calls INTEGER NOT NULL DEFAULT 500,
                updated_at DOUBLE PRECISION NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS third_party_usage_daily (
                day_key TEXT PRIMARY KEY,
                google_daily_requests INTEGER NOT NULL DEFAULT 0,
                google_daily_elements INTEGER NOT NULL DEFAULT 0,
                llm_gemini_calls INTEGER NOT NULL DEFAULT 0,
                llm_openai_calls INTEGER NOT NULL DEFAULT 0,
                llm_claude_calls INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS third_party_usage_monthly (
                month_key TEXT PRIMARY KEY,
                google_monthly_elements INTEGER NOT NULL DEFAULT 0
            )
            """
        )


def load_config() -> LimitsConfigRow:
    """Load the singleton limits configuration row, seeding defaults when missing."""
    with get_connection() as connection:
        row: dict[str, object] | None = connection.execute(
            """
            SELECT
                routing_enabled,
                google_daily_request_limit,
                google_daily_element_limit,
                google_monthly_element_limit,
                llm_gemini_daily_calls,
                llm_openai_daily_calls,
                llm_claude_daily_calls
            FROM third_party_limits_config
            WHERE id = %s
            """,
            (CONFIG_ROW_ID,),
        ).fetchone()
    if row is None:
        now: float = time.time()
        with get_connection() as connection:
            connection.execute(
                """
                INSERT INTO third_party_limits_config (
                    id,
                    routing_enabled,
                    google_daily_request_limit,
                    google_daily_element_limit,
                    google_monthly_element_limit,
                    llm_gemini_daily_calls,
                    llm_openai_daily_calls,
                    llm_claude_daily_calls,
                    updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    CONFIG_ROW_ID,
                    DEFAULT_ROUTING_ENABLED,
                    DEFAULT_GOOGLE_DAILY_REQUEST_LIMIT,
                    DEFAULT_GOOGLE_DAILY_ELEMENT_LIMIT,
                    DEFAULT_GOOGLE_MONTHLY_ELEMENT_LIMIT,
                    DEFAULT_LLM_GEMINI_DAILY_CALLS,
                    DEFAULT_LLM_OPENAI_DAILY_CALLS,
                    DEFAULT_LLM_CLAUDE_DAILY_CALLS,
                    now,
                ),
            )
        return load_config()
    return LimitsConfigRow(
        routing_enabled=bool(row["routing_enabled"]),
        google_daily_request_limit=int(row["google_daily_request_limit"]),
        google_daily_element_limit=int(row["google_daily_element_limit"]),
        google_monthly_element_limit=int(row["google_monthly_element_limit"]),
        llm_gemini_daily_calls=int(row["llm_gemini_daily_calls"]),
        llm_openai_daily_calls=int(row["llm_openai_daily_calls"]),
        llm_claude_daily_calls=int(row["llm_claude_daily_calls"]),
    )


def save_config(
    *,
    routing_enabled: bool | None = None,
    google_daily_request_limit: int | None = None,
    google_daily_element_limit: int | None = None,
    google_monthly_element_limit: int | None = None,
    llm_gemini_daily_calls: int | None = None,
    llm_openai_daily_calls: int | None = None,
    llm_claude_daily_calls: int | None = None,
) -> LimitsConfigRow:
    """Persist updated limits from admin UI."""
    current: LimitsConfigRow = load_config()
    updated: LimitsConfigRow = LimitsConfigRow(
        routing_enabled=(
            routing_enabled if routing_enabled is not None else current.routing_enabled
        ),
        google_daily_request_limit=(
            google_daily_request_limit
            if google_daily_request_limit is not None
            else current.google_daily_request_limit
        ),
        google_daily_element_limit=(
            google_daily_element_limit
            if google_daily_element_limit is not None
            else current.google_daily_element_limit
        ),
        google_monthly_element_limit=(
            google_monthly_element_limit
            if google_monthly_element_limit is not None
            else current.google_monthly_element_limit
        ),
        llm_gemini_daily_calls=(
            llm_gemini_daily_calls
            if llm_gemini_daily_calls is not None
            else current.llm_gemini_daily_calls
        ),
        llm_openai_daily_calls=(
            llm_openai_daily_calls
            if llm_openai_daily_calls is not None
            else current.llm_openai_daily_calls
        ),
        llm_claude_daily_calls=(
            llm_claude_daily_calls
            if llm_claude_daily_calls is not None
            else current.llm_claude_daily_calls
        ),
    )
    now: float = time.time()
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE third_party_limits_config
            SET
                routing_enabled = %s,
                google_daily_request_limit = %s,
                google_daily_element_limit = %s,
                google_monthly_element_limit = %s,
                llm_gemini_daily_calls = %s,
                llm_openai_daily_calls = %s,
                llm_claude_daily_calls = %s,
                updated_at = %s
            WHERE id = %s
            """,
            (
                updated.routing_enabled,
                max(0, updated.google_daily_request_limit),
                max(0, updated.google_daily_element_limit),
                max(0, updated.google_monthly_element_limit),
                max(0, updated.llm_gemini_daily_calls),
                max(0, updated.llm_openai_daily_calls),
                max(0, updated.llm_claude_daily_calls),
                now,
                CONFIG_ROW_ID,
            ),
        )
    return updated


def _ensure_daily_row(day_key: str) -> None:
    """Create a daily usage row when missing."""
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO third_party_usage_daily (day_key)
            VALUES (%s)
            ON CONFLICT (day_key) DO NOTHING
            """,
            (day_key,),
        )


def _ensure_monthly_row(month_key: str) -> None:
    """Create a monthly usage row when missing."""
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO third_party_usage_monthly (month_key)
            VALUES (%s)
            ON CONFLICT (month_key) DO NOTHING
            """,
            (month_key,),
        )


def load_usage(day_key: str, month_key: str) -> UsageState:
    """Load usage counters for the given UTC day and month keys."""
    _ensure_daily_row(day_key)
    _ensure_monthly_row(month_key)
    with get_connection() as connection:
        daily: dict[str, object] | None = connection.execute(
            """
            SELECT
                google_daily_requests,
                google_daily_elements,
                llm_gemini_calls,
                llm_openai_calls,
                llm_claude_calls
            FROM third_party_usage_daily
            WHERE day_key = %s
            """,
            (day_key,),
        ).fetchone()
        monthly: dict[str, object] | None = connection.execute(
            """
            SELECT google_monthly_elements
            FROM third_party_usage_monthly
            WHERE month_key = %s
            """,
            (month_key,),
        ).fetchone()
    if daily is None:
        raise RuntimeError("third_party_usage_daily row is missing.")
    monthly_elements: int = int(monthly["google_monthly_elements"]) if monthly else 0
    return UsageState(
        day_key=day_key,
        month_key=month_key,
        google_daily_requests=int(daily["google_daily_requests"]),
        google_daily_elements=int(daily["google_daily_elements"]),
        google_monthly_elements=monthly_elements,
        llm_daily_calls={
            "gemini": int(daily["llm_gemini_calls"]),
            "openai": int(daily["llm_openai_calls"]),
            "claude": int(daily["llm_claude_calls"]),
        },
    )


def increment_google_usage(
    day_key: str,
    month_key: str,
    requests: int,
    elements: int,
) -> UsageState:
    """Atomically increment Google Maps usage counters."""
    if requests <= 0 and elements <= 0:
        return load_usage(day_key, month_key)
    _ensure_daily_row(day_key)
    _ensure_monthly_row(month_key)
    with get_connection() as connection:
        connection.execute(
            """
            UPDATE third_party_usage_daily
            SET
                google_daily_requests = google_daily_requests + %s,
                google_daily_elements = google_daily_elements + %s
            WHERE day_key = %s
            """,
            (max(requests, 0), max(elements, 0), day_key),
        )
        connection.execute(
            """
            UPDATE third_party_usage_monthly
            SET google_monthly_elements = google_monthly_elements + %s
            WHERE month_key = %s
            """,
            (max(elements, 0), month_key),
        )
    return load_usage(day_key, month_key)


def increment_llm_usage(day_key: str, provider_name: str) -> UsageState:
    """Atomically increment one LLM provider's daily call counter."""
    normalized: str = (
        "gemini" if provider_name.lower() in {"gmini", "gemini"} else provider_name.lower()
    )
    column_map: dict[str, str] = {
        "gemini": "llm_gemini_calls",
        "openai": "llm_openai_calls",
        "claude": "llm_claude_calls",
    }
    column: str | None = column_map.get(normalized)
    if column is None:
        return load_usage(day_key, _month_key_from_day(day_key))
    _ensure_daily_row(day_key)
    with get_connection() as connection:
        connection.execute(
            f"""
            UPDATE third_party_usage_daily
            SET {column} = {column} + 1
            WHERE day_key = %s
            """,
            (day_key,),
        )
    month_key: str = _month_key_from_day(day_key)
    return load_usage(day_key, month_key)


def _month_key_from_day(day_key: str) -> str:
    """Derive YYYY-MM month key from an ISO day key."""
    return day_key[:7]


def config_to_api_dict(config: LimitsConfigRow, usage: UsageState) -> dict[str, Any]:
    """Serialize config and usage for admin API responses."""
    return {
        "google_maps": {
            "routing_enabled": config.routing_enabled,
            "daily_request_limit": config.google_daily_request_limit,
            "daily_element_limit": config.google_daily_element_limit,
            "monthly_element_limit": config.google_monthly_element_limit,
            "usage": {
                "day_key": usage.day_key,
                "month_key": usage.month_key,
                "daily_requests": usage.google_daily_requests,
                "daily_elements": usage.google_daily_elements,
                "monthly_elements": usage.google_monthly_elements,
            },
        },
        "llm": {
            "gemini_daily_calls": config.llm_gemini_daily_calls,
            "openai_daily_calls": config.llm_openai_daily_calls,
            "claude_daily_calls": config.llm_claude_daily_calls,
            "usage": {
                "day_key": usage.day_key,
                "daily_calls": dict(usage.llm_daily_calls),
            },
        },
    }
