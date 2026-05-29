"""FastAPI application for openvibe-ai recommendation engine."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from providers.base import BaseProvider
from providers.gemini import GeminiProvider
from providers.openai import OpenAIProvider
from admin.router import router as admin_router
from cache import cache_manager
from routing.service import enrich_recommendations_with_travel
from trip_info import estimate_driving_time_minutes, estimate_walking_time_minutes

logger: logging.Logger = logging.getLogger("openvibe-ai")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

app: FastAPI = FastAPI(title="openvibe-ai", version="1.0.0")
app.include_router(admin_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PROMPT_PATH: Path = Path(__file__).parent / "prompts" / "v1-recommend.txt"
ROOT_ENV_PATH: Path = Path(__file__).resolve().parents[2] / ".env"
DATABASE_DIR: Path = Path(__file__).resolve().parents[1] / "database"
MODEL_TIMEOUT_SECONDS: float = 10.0
DEFAULT_DISTANCE_KM: float = 5.0
EXPANDED_DISTANCE_KM: float = 12.0
FALLBACK_POI_LIMIT: int = 6
SUPPORTED_PROVIDERS: tuple[str, ...] = ("gemini", "openai", "claude")
ALLOWED_CLIENT_SOURCES: frozenset[str] = frozenset({"web", "line", "admin_debug", "api"})
PROVIDER_ENV_KEYS: dict[str, str] = {
    "gemini": "GEMINI_API_KEY",
    "openai": "OPENAI_API_KEY",
    "claude": "ANTHROPIC_API_KEY",
}

if str(DATABASE_DIR) not in sys.path:
    sys.path.append(str(DATABASE_DIR))

from db import init_database
from crawler.import_open_data import run_import_once
from geo_utils import fetch_nearby_pois_from_db

open_data_sync_task: asyncio.Task[None] | None = None


class RecommendRequest(BaseModel):
    """Request payload for vibe-based recommendations."""

    latitude: float = Field(..., description="Latitude of user location.")
    longitude: float = Field(..., description="Longitude of user location.")
    weather: str = Field(
        default="unknown",
        description="Current weather, e.g. raining, sunny.",
    )
    mood_vibe: str = Field(..., description="Free-form mood and intent signal.")
    category: Literal["EATS", "ENTERTAINMENT"] = Field(
        default="EATS",
        description="Recommendation category.",
    )
    provider: Literal["gemini", "gmini", "openai", "claude"] = Field(
        default="gmini",
        description="Primary model provider.",
    )


class RecommendationItem(BaseModel):
    """One POI recommendation item."""

    id: str | None = None
    name: str
    type: str
    reason: str
    confidence_score: float = Field(..., ge=0.1, le=1.0)
    latitude: float | None = None
    longitude: float | None = None
    distance_km: float | None = Field(
        default=None,
        description="Straight-line distance from user to POI in kilometers.",
    )
    walking_time_minutes: int | None = Field(
        default=None,
        description="Estimated walking time from straight-line distance.",
    )
    driving_time_minutes: int | None = Field(
        default=None,
        description="Estimated urban driving time from straight-line distance.",
    )
    distance_source: Literal["google", "straight_line"] | None = Field(
        default=None,
        description="Whether distance/duration came from Google routing or fallback.",
    )
    distance_text: str | None = Field(
        default=None,
        description="Human-readable road distance from Google (when available).",
    )
    walking_duration_text: str | None = Field(
        default=None,
        description="Human-readable walking duration from Google (when available).",
    )
    driving_duration_text: str | None = Field(
        default=None,
        description="Human-readable driving duration from Google (when available).",
    )


class RecommendResponse(BaseModel):
    """Response payload for recommendation route with cache diagnostics."""

    recommendations: list[RecommendationItem]
    cached: bool
    execution_time_ms: int


def load_system_prompt() -> str:
    """Load system prompt text from prompt file.

    Returns:
        The full system prompt text.
    """
    try:
        return PROMPT_PATH.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        logger.exception("System prompt file missing at %s", PROMPT_PATH)
        raise RuntimeError("System prompt file not found.") from exc


def load_env_file() -> None:
    """Load environment variables from project root .env file if present."""
    if not ROOT_ENV_PATH.exists():
        logger.warning("No .env file found at %s", ROOT_ENV_PATH)
        return

    for raw_line in ROOT_ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def normalize_provider_name(provider_name: str) -> str:
    """Normalize provider aliases to canonical provider keys."""
    if provider_name == "gmini":
        return "gemini"
    return provider_name


def resolve_client_source(
    request: Request | None,
    client_source: str | None = None,
) -> str:
    """Resolve recommendation client source from explicit arg or request header."""
    if client_source and client_source in ALLOWED_CLIENT_SOURCES:
        return client_source
    if request is not None:
        header_value: str = request.headers.get("X-Client-Source", "").strip().lower()
        if header_value in ALLOWED_CLIENT_SOURCES:
            return header_value
    return "api"


def compact_recommendations_for_log(
    items: list[RecommendationItem],
) -> list[dict[str, Any]]:
    """Build a compact JSON-safe list for recommendation log storage."""
    compact: list[dict[str, Any]] = []
    for item in items:
        reason: str = item.reason
        if len(reason) > 200:
            reason = reason[:197] + "..."
        compact.append(
            {
                "name": item.name,
                "type": item.type,
                "confidence_score": item.confidence_score,
                "reason": reason,
            }
        )
    return compact


def schedule_recommendation_log(
    *,
    source: str,
    status: str,
    payload: RecommendRequest,
    provider_used: str | None = None,
    cached: bool = False,
    execution_time_ms: int | None = None,
    item_count: int = 0,
    error_message: str | None = None,
    recommendations: list[dict[str, Any]] | None = None,
) -> None:
    """Persist recommendation log asynchronously without blocking the response."""

    async def _write_log() -> None:
        from recommendation_logs import insert_recommendation_log

        try:
            await asyncio.to_thread(
                insert_recommendation_log,
                source=source,
                status=status,
                category=payload.category,
                mood_vibe=payload.mood_vibe,
                latitude=payload.latitude,
                longitude=payload.longitude,
                weather=payload.weather,
                provider_requested=payload.provider,
                provider_used=provider_used,
                cached=cached,
                execution_time_ms=execution_time_ms,
                item_count=item_count,
                error_message=error_message,
                recommendations=recommendations,
            )
        except Exception:
            logger.exception("Failed to persist recommendation log.")

    asyncio.create_task(_write_log())


def get_no_failover_enabled() -> bool:
    """Return whether failover is disabled by environment setting."""
    raw: str = os.getenv("NO_FAILOVER", "false").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def get_open_data_sync_enabled() -> bool:
    """Return whether periodic open-data sync is enabled on app startup."""
    raw: str = os.getenv("OPEN_DATA_SYNC_ON_STARTUP", "false").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def get_open_data_sync_interval_minutes() -> int:
    """Return periodic open-data sync interval in minutes."""
    raw: str = os.getenv("OPEN_DATA_SYNC_INTERVAL_MINUTES", "60").strip()
    try:
        parsed: int = int(raw)
    except ValueError as exc:
        raise RuntimeError("OPEN_DATA_SYNC_INTERVAL_MINUTES must be an integer.") from exc
    return max(parsed, 1)


def is_provider_configured(provider_name: str) -> bool:
    """Check whether provider has a non-placeholder API key configured."""
    env_key: str = PROVIDER_ENV_KEYS[provider_name]
    value: str | None = os.getenv(env_key)
    if not value:
        return False
    lowered = value.lower()
    if lowered.startswith("your_") or "api_key" in lowered:
        return False
    return True


def is_non_retryable_error(exc: Exception) -> bool:
    """Return True when error indicates credential/config issue.

    Args:
        exc: Exception raised by provider call path.

    Returns:
        True if retry/failover should stop for this error.
    """
    text: str = f"{type(exc).__name__} {exc}".lower()
    markers: tuple[str, ...] = (
        "authentication",
        "unauthorized",
        "invalid api key",
        "api key",
        "token_not_found_in_db",
        "401",
    )
    return any(marker in text for marker in markers)


def build_poi_context(pois: list[dict[str, Any]]) -> str:
    """Serialize candidate POIs into a readable context block.

    Args:
        pois: Candidate POI list for AI selection.

    Returns:
        Multi-line context string with key POI fields.
    """
    lines: list[str] = []
    for poi in pois:
        tags: str = ", ".join(poi.get("vibe_tags", []))
        lines.append(
            (
                f"- id: {poi['id']}\n"
                f"  name: {poi['name']}\n"
                f"  type: {poi['type']}\n"
                f"  distance_km: {poi.get('distance_km', 'n/a')}\n"
                f"  vibe_tags: [{tags}]\n"
                f"  description: {poi['description']}"
            )
        )
    return "\n".join(lines)


def compose_system_prompt(
    base_system_prompt: str,
    candidate_pois: list[dict[str, Any]],
) -> str:
    """Append candidate POI context to system prompt.

    Args:
        base_system_prompt: Prompt template loaded from file.
        candidate_pois: Nearby or fallback POIs for model selection.

    Returns:
        Final system prompt string with candidate POI context.
    """
    poi_context: str = build_poi_context(candidate_pois)
    return (
        f"{base_system_prompt}\n\n"
        "MANDATORY CONSTRAINTS:\n"
        "- You MUST choose 1 to 3 POIs only from the candidate pool below.\n"
        "- You MUST use exact POI names as listed below.\n"
        "- You MUST NOT invent, translate, or hallucinate any new place.\n\n"
        "Real POI Candidate Pool:\n"
        f"{poi_context}\n"
    )


def build_user_prompt(payload: RecommendRequest, search_radius_km: float) -> str:
    """Build the model user prompt from request payload.

    Args:
        payload: Recommendation request from API caller.

    Returns:
        A compact instruction string with context fields.
    """
    return (
        "Generate 1 to 3 recommendations as strict JSON array.\n"
        f"latitude: {payload.latitude}\n"
        f"longitude: {payload.longitude}\n"
        f"search_radius_km: {search_radius_km}\n"
        f"weather: {payload.weather}\n"
        f"mood_vibe: {payload.mood_vibe}\n"
        f"category: {payload.category}\n"
    )


def filter_category_pois(
    pois: list[dict[str, Any]],
    category: Literal["EATS", "ENTERTAINMENT"],
) -> list[dict[str, Any]]:
    """Filter POIs by request category."""
    return [poi for poi in pois if poi.get("type") == category]


def pick_fallback_pois(
    category: Literal["EATS", "ENTERTAINMENT"],
    user_lat: float,
    user_lng: float,
) -> list[dict[str, Any]]:
    """Pick fallback POIs when nearby filtering returns empty list."""
    all_pois: list[dict[str, Any]] = fetch_nearby_pois_from_db(
        user_lat=user_lat,
        user_lng=user_lng,
        max_distance_km=999.0,
    )
    category_pois: list[dict[str, Any]] = filter_category_pois(all_pois, category)
    if not category_pois:
        return []
    return category_pois[:FALLBACK_POI_LIMIT]


def resolve_candidate_pois(payload: RecommendRequest) -> tuple[list[dict[str, Any]], float]:
    """Resolve nearby candidate POIs with expanded-radius and fallback strategy.

    Args:
        payload: Incoming recommendation request.

    Returns:
        Candidate POI list and the radius used to derive candidates.
    """
    nearby_pois: list[dict[str, Any]] = fetch_nearby_pois_from_db(
        user_lat=payload.latitude,
        user_lng=payload.longitude,
        max_distance_km=DEFAULT_DISTANCE_KM,
    )
    nearby_pois = filter_category_pois(nearby_pois, payload.category)
    if nearby_pois:
        return nearby_pois, DEFAULT_DISTANCE_KM

    expanded_pois: list[dict[str, Any]] = fetch_nearby_pois_from_db(
        user_lat=payload.latitude,
        user_lng=payload.longitude,
        max_distance_km=EXPANDED_DISTANCE_KM,
    )
    expanded_pois = filter_category_pois(expanded_pois, payload.category)
    if expanded_pois:
        return expanded_pois, EXPANDED_DISTANCE_KM

    fallback_pois: list[dict[str, Any]] = pick_fallback_pois(
        category=payload.category,
        user_lat=payload.latitude,
        user_lng=payload.longitude,
    )
    return fallback_pois, 999.0


def build_provider(provider_name: str) -> BaseProvider:
    """Construct provider instance by provider name.

    Args:
        provider_name: Provider key ('gemini', 'openai', or 'claude').

    Returns:
        A provider implementation instance.
    """
    if provider_name == "gemini":
        return GeminiProvider()
    if provider_name == "openai":
        return OpenAIProvider()
    if provider_name == "claude":
        from providers.claude import ClaudeProvider

        return ClaudeProvider()
    raise ValueError(f"Unsupported provider: {provider_name}")


def build_provider_order(primary_name: str) -> list[str]:
    """Build failover order starting from primary provider.

    Args:
        primary_name: Primary provider selected by caller.

    Returns:
        Ordered provider list where primary is first.
    """
    canonical_primary: str = normalize_provider_name(primary_name)
    if get_no_failover_enabled():
        return [canonical_primary]

    ordered: list[str] = [canonical_primary] + [
        provider for provider in SUPPORTED_PROVIDERS if provider != canonical_primary
    ]
    configured: list[str] = [p for p in ordered if is_provider_configured(p)]
    if configured:
        return configured
    return [canonical_primary]


@app.on_event("startup")
async def on_startup() -> None:
    """Load environment and print startup diagnostics."""
    global open_data_sync_task
    load_env_file()
    from third_party_limits import init_third_party_limits

    init_third_party_limits()
    await asyncio.to_thread(init_database)
    configured = [p for p in SUPPORTED_PROVIDERS if is_provider_configured(p)]
    sync_enabled: bool = get_open_data_sync_enabled()
    sync_interval_minutes: int = get_open_data_sync_interval_minutes()
    if sync_enabled and open_data_sync_task is None:
        open_data_sync_task = asyncio.create_task(
            periodic_open_data_sync(sync_interval_minutes)
        )
    logger.info(
        (
            "openvibe-ai startup complete no_failover=%s configured_providers=%s "
            "prompt=%s open_data_sync=%s interval_minutes=%s"
        ),
        get_no_failover_enabled(),
        configured,
        PROMPT_PATH,
        sync_enabled,
        sync_interval_minutes,
    )


@app.on_event("shutdown")
async def on_shutdown() -> None:
    """Cancel periodic synchronization task gracefully on app shutdown."""
    global open_data_sync_task
    if open_data_sync_task is None:
        return
    open_data_sync_task.cancel()
    try:
        await open_data_sync_task
    except asyncio.CancelledError:
        logger.info("Periodic open-data sync task cancelled.")
    finally:
        open_data_sync_task = None


async def periodic_open_data_sync(interval_minutes: int) -> None:
    """Periodically synchronize Taiwan open data into PostgreSQL.

    Args:
        interval_minutes: Delay between sync cycles, in minutes.
    """
    interval_seconds: int = max(interval_minutes, 1) * 60
    while True:
        try:
            inserted_count: int = await asyncio.to_thread(run_import_once)
            logger.info(
                "Periodic open-data sync completed inserted_rows=%d interval_minutes=%d",
                inserted_count,
                interval_minutes,
            )
        except Exception:
            logger.exception("Periodic open-data sync failed.")
        await asyncio.sleep(interval_seconds)


def parse_recommendation_items(raw_text: str) -> list[RecommendationItem]:
    """Parse and validate recommendation JSON.

    Args:
        raw_text: Raw model output text.

    Returns:
        Parsed and validated recommendation list.
    """
    cleaned: str = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        # Fallback: extract likely JSON segment from mixed text output.
        start_candidates: list[int] = [
            idx for idx in (cleaned.find("["), cleaned.find("{")) if idx != -1
        ]
        if not start_candidates:
            logger.exception("Model output is not valid JSON: %s", raw_text)
            raise ValueError("Model output is not valid JSON.")
        start_idx: int = min(start_candidates)
        end_idx: int = max(cleaned.rfind("]"), cleaned.rfind("}"))
        if end_idx <= start_idx:
            logger.exception("Model output is not valid JSON: %s", raw_text)
            raise ValueError("Model output is not valid JSON.")
        segment: str = cleaned[start_idx : end_idx + 1]
        try:
            parsed = json.loads(segment)
        except json.JSONDecodeError as exc:
            logger.exception("Model output is not valid JSON: %s", raw_text)
            raise ValueError("Model output is not valid JSON.") from exc

    # Some models may wrap output in {"items": [...]}; normalize to array.
    if isinstance(parsed, dict) and "items" in parsed:
        parsed = parsed["items"]

    if not isinstance(parsed, list):
        raise ValueError("Model output must be a JSON array.")
    if not 1 <= len(parsed) <= 3:
        raise ValueError("Model output must contain 1 to 3 recommendations.")

    items: list[RecommendationItem] = []
    for item in parsed:
        validated = RecommendationItem.model_validate(item)
        items.append(validated)
    return items


def validate_items_with_candidates(
    items: list[RecommendationItem],
    candidate_pois: list[dict[str, Any]],
) -> None:
    """Ensure model output only references candidate POI names.

    Args:
        items: Parsed recommendation items from model output.
        candidate_pois: Allowed POI list in current request context.

    Raises:
        ValueError: If any recommended name is not in candidate list.
    """
    allowed_names: set[str] = {str(poi["name"]) for poi in candidate_pois}
    invalid_names: list[str] = [item.name for item in items if item.name not in allowed_names]
    if invalid_names:
        raise ValueError(
            "Model recommended POIs outside candidate pool: "
            + ", ".join(invalid_names)
        )


def enrich_items_with_poi_location(
    items: list[RecommendationItem],
    candidate_pois: list[dict[str, Any]],
) -> list[RecommendationItem]:
    """Attach POI identity and coordinates to recommendation items.

    Args:
        items: Parsed recommendation items from model output.
        candidate_pois: Candidate POIs used for current recommendation generation.

    Returns:
        Recommendation items enriched with id and lat/lng fields for map usage.
    """
    candidate_by_name: dict[str, dict[str, Any]] = {
        str(poi["name"]): poi for poi in candidate_pois
    }
    enriched_items: list[RecommendationItem] = []
    for item in items:
        poi: dict[str, Any] | None = candidate_by_name.get(item.name)
        if poi is None:
            enriched_items.append(item)
            continue

        distance_km_raw = poi.get("distance_km")
        distance_km: float | None = (
            float(distance_km_raw) if distance_km_raw is not None else None
        )
        walking_time_minutes: int | None = None
        driving_time_minutes: int | None = None
        if distance_km is not None:
            walking_time_minutes = estimate_walking_time_minutes(distance_km)
            driving_time_minutes = estimate_driving_time_minutes(distance_km)

        enriched_items.append(
            RecommendationItem(
                id=str(poi["id"]),
                name=item.name,
                type=item.type,
                reason=item.reason,
                confidence_score=item.confidence_score,
                latitude=float(poi["latitude"]),
                longitude=float(poi["longitude"]),
                distance_km=distance_km,
                walking_time_minutes=walking_time_minutes,
                driving_time_minutes=driving_time_minutes,
                distance_source="straight_line" if distance_km is not None else None,
            )
        )
    return enriched_items


async def apply_travel_enrichment(
    items: list[RecommendationItem],
    user_lat: float,
    user_lng: float,
) -> list[RecommendationItem]:
    """Apply Google routing metrics with straight-line fallback already on items.

    Args:
        items: Recommendations with optional straight-line travel fields.
        user_lat: User latitude for routing origin.
        user_lng: User longitude for routing origin.

    Returns:
        Items with Google road metrics when configured and successful.
    """
    enriched: list[RecommendationItem] = await enrich_recommendations_with_travel(
        items,
        user_lat=user_lat,
        user_lng=user_lng,
    )
    return [RecommendationItem.model_validate(item) for item in enriched]


async def call_provider_with_timeout(
    provider: BaseProvider,
    user_prompt: str,
    system_prompt: str,
    *,
    provider_name: str,
) -> str:
    """Call one provider with timeout protection and daily quota guard.

    Args:
        provider: Selected AI provider.
        user_prompt: User-level prompt.
        system_prompt: System-level prompt.
        provider_name: Provider identifier for quota accounting.

    Returns:
        Provider raw response string.

    Raises:
        HTTPException: When the provider's daily call limit is exhausted.
    """
    from third_party_limits import can_consume_llm, consume_llm

    if not can_consume_llm(provider_name):
        raise HTTPException(
            status_code=429,
            detail=f"Daily LLM call limit reached for provider={provider_name}.",
        )
    response: str = await asyncio.wait_for(
        provider.generate_recommendation(user_prompt, system_prompt),
        timeout=MODEL_TIMEOUT_SECONDS,
    )
    consume_llm(provider_name)
    return response


@app.post("/api/v1/recommend", response_model=RecommendResponse)
async def recommend_http(
    payload: RecommendRequest,
    request: Request,
) -> RecommendResponse:
    """HTTP entrypoint for recommendation generation."""
    return await recommend(payload, request=request)


async def recommend(
    payload: RecommendRequest,
    request: Request | None = None,
    *,
    client_source: str | None = None,
) -> RecommendResponse:
    """Generate recommendations with automatic provider failover.

    Args:
        payload: Incoming recommendation request.
        request: Optional FastAPI request for client source header.
        client_source: Explicit source when called internally (e.g. admin_debug).

    Returns:
        A validated list of 1 to 3 recommendation items.
    """
    start_time: float = time.perf_counter()
    load_env_file()
    resolved_source: str = resolve_client_source(request, client_source)
    cached_result: dict[str, Any] | None = await asyncio.to_thread(
        cache_manager.get_cached_recommendation,
        payload.mood_vibe,
        payload.latitude,
        payload.longitude,
        payload.category,
    )
    if cached_result is not None:
        cached_items: list[RecommendationItem] = [
            RecommendationItem.model_validate(item)
            for item in cached_result["recommendations"]
        ]
        execution_time_ms: int = int((time.perf_counter() - start_time) * 1000)
        logger.info(
            "Semantic cache hit category=%s similarity=%.4f execution_time_ms=%d",
            payload.category,
            float(cached_result["similarity"]),
            execution_time_ms,
        )
        cached_items = await apply_travel_enrichment(
            cached_items,
            user_lat=payload.latitude,
            user_lng=payload.longitude,
        )
        schedule_recommendation_log(
            source=resolved_source,
            status="cached",
            payload=payload,
            cached=True,
            execution_time_ms=execution_time_ms,
            item_count=len(cached_items),
            recommendations=compact_recommendations_for_log(cached_items),
        )
        return RecommendResponse(
            recommendations=cached_items,
            cached=True,
            execution_time_ms=execution_time_ms,
        )

    base_system_prompt: str = load_system_prompt()
    candidate_pois, search_radius_km = await asyncio.to_thread(resolve_candidate_pois, payload)
    if not candidate_pois:
        execution_time_ms = int((time.perf_counter() - start_time) * 1000)
        schedule_recommendation_log(
            source=resolved_source,
            status="failed",
            payload=payload,
            cached=False,
            execution_time_ms=execution_time_ms,
            item_count=0,
            error_message="No POI candidates available in PostgreSQL database.",
        )
        raise HTTPException(
            status_code=503,
            detail="No POI candidates available in PostgreSQL database.",
        )
    system_prompt: str = compose_system_prompt(base_system_prompt, candidate_pois)
    user_prompt: str = build_user_prompt(payload, search_radius_km=search_radius_km)
    logger.info(
        "Resolved POI candidates category=%s radius_km=%s count=%d",
        payload.category,
        search_radius_km,
        len(candidate_pois),
    )

    provider_order: list[str] = build_provider_order(payload.provider)
    logger.info(
        "Resolved provider order primary=%s order=%s",
        payload.provider,
        provider_order,
    )

    last_error: Exception | None = None
    last_provider: str | None = None

    for provider_name in provider_order:
        try:
            logger.info("Calling provider=%s for /api/v1/recommend", provider_name)
            provider = build_provider(provider_name)
            raw_response: str = await call_provider_with_timeout(
                provider=provider,
                user_prompt=user_prompt,
                system_prompt=system_prompt,
                provider_name=provider_name,
            )
            items = parse_recommendation_items(raw_response)
            validate_items_with_candidates(items, candidate_pois)
            items = enrich_items_with_poi_location(items, candidate_pois)
            items = await apply_travel_enrichment(
                items,
                user_lat=payload.latitude,
                user_lng=payload.longitude,
            )
            logger.info(
                "Provider succeeded provider=%s items=%d",
                provider_name,
                len(items),
            )
            response_payload: list[dict[str, Any]] = [
                item.model_dump(mode="json") for item in items
            ]
            asyncio.create_task(
                asyncio.to_thread(
                    cache_manager.set_cache,
                    payload.mood_vibe,
                    payload.latitude,
                    payload.longitude,
                    payload.category,
                    response_payload,
                )
            )
            execution_time_ms = int((time.perf_counter() - start_time) * 1000)
            schedule_recommendation_log(
                source=resolved_source,
                status="success",
                payload=payload,
                provider_used=provider_name,
                cached=False,
                execution_time_ms=execution_time_ms,
                item_count=len(items),
                recommendations=compact_recommendations_for_log(items),
            )
            return RecommendResponse(
                recommendations=items,
                cached=False,
                execution_time_ms=execution_time_ms,
            )
        except Exception as exc:
            last_error = exc
            last_provider = provider_name
            if is_non_retryable_error(exc):
                logger.exception(
                    "Provider non-retryable failure provider=%s, stop failover.",
                    provider_name,
                )
                break
            logger.exception(
                "Provider failed provider=%s, trying failover if available.",
                provider_name,
            )

    logger.exception("All providers failed for /api/v1/recommend")
    error_summary: str = (
        f"{type(last_error).__name__}: {last_error}"
        if last_error is not None
        else "unknown"
    )
    execution_time_ms = int((time.perf_counter() - start_time) * 1000)
    schedule_recommendation_log(
        source=resolved_source,
        status="failed",
        payload=payload,
        provider_used=last_provider,
        cached=False,
        execution_time_ms=execution_time_ms,
        item_count=0,
        error_message=error_summary,
    )
    raise HTTPException(
        status_code=503,
        detail=(
            "Recommendation service unavailable after failover. "
            f"Provider: {last_provider}, Last error: {error_summary}"
        ),
    )
