"""Admin API routes for internal operations."""

from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from admin.deps import verify_admin_key
from cache import cache_manager

router: APIRouter = APIRouter(
    prefix="/api/v1/admin",
    tags=["admin"],
    dependencies=[Depends(verify_admin_key)],
)

_import_job_running: bool = False
PROMPTS_DIR: Path = Path(__file__).resolve().parents[1] / "prompts"
DATABASE_DIR: Path = Path(__file__).resolve().parents[2] / "database"


class PoiCreateRequest(BaseModel):
    """Payload to create a POI."""

    name: str
    type: Literal["EATS", "ENTERTAINMENT"]
    latitude: float
    longitude: float
    vibe_tags: list[str] = Field(default_factory=list)
    description: str = ""


class PoiUpdateRequest(BaseModel):
    """Payload to update a POI."""

    name: str | None = None
    type: Literal["EATS", "ENTERTAINMENT"] | None = None
    latitude: float | None = None
    longitude: float | None = None
    vibe_tags: list[str] | None = None
    description: str | None = None
    is_active: bool | None = None


class DebugRecommendRequest(BaseModel):
    """Debug recommendation playground payload."""

    latitude: float
    longitude: float
    weather: str = "unknown"
    mood_vibe: str
    category: Literal["EATS", "ENTERTAINMENT"] = "EATS"
    provider: Literal["gemini", "gmini", "openai", "claude"] = "gmini"
    skip_cache: bool = True


class SemanticCacheDeleteRequest(BaseModel):
    """Filter for semantic cache deletion."""

    keyword: str | None = None
    category: str | None = None
    clear_all: bool = False


class LineCacheDeleteRequest(BaseModel):
    """Delete LINE cache by user id suffix."""

    user_id_suffix: str


def _mask_secret(value: str | None) -> str:
    """Mask API key for config display."""
    if not value:
        return "not_set"
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}...{value[-4:]}"


def _is_provider_configured(provider_name: str) -> bool:
    """Check provider key presence (delegates to main module at runtime)."""
    from main import is_provider_configured as check

    return check(provider_name)


def _build_alerts(stats: dict[str, Any]) -> list[dict[str, str]]:
    """Build dashboard alert messages from stats."""
    alerts: list[dict[str, str]] = []
    poi_by_type: dict[str, int] = stats.get("poi_by_type", {})
    if poi_by_type.get("ENTERTAINMENT", 0) == 0:
        alerts.append(
            {
                "level": "warning",
                "message": "ENTERTAINMENT POI count is zero; recommend API may return 503.",
            }
        )
    cache_stats: dict[str, Any] = stats.get("semantic_cache", {})
    if not cache_stats.get("file_exists", True) and cache_stats.get("entry_count", 0) == 0:
        alerts.append(
            {
                "level": "info",
                "message": "Semantic cache file is empty or missing.",
            }
        )
    days_since_import: float | None = stats.get("days_since_last_successful_import")
    if days_since_import is not None and days_since_import > 7:
        alerts.append(
            {
                "level": "warning",
                "message": f"No successful import in {days_since_import:.1f} days.",
            }
        )
    if not stats.get("no_failover") and not stats.get("any_provider_configured"):
        alerts.append(
            {
                "level": "error",
                "message": "No LLM provider API keys configured and failover is enabled.",
            }
        )
    return alerts


@router.get("/stats")
async def get_stats() -> dict[str, Any]:
    """Return dashboard aggregate statistics and alerts."""
    from import_runs import get_latest_successful_import
    from location_cache_admin import count_valid_location_cache_entries
    from poi_admin import count_pois_by_type

    poi_by_type: dict[str, int] = await asyncio.to_thread(count_pois_by_type)
    cache_stats: dict[str, Any] = cache_manager.get_stats()
    line_cache_valid: int = await asyncio.to_thread(count_valid_location_cache_entries)
    latest_import: dict[str, Any] | None = await asyncio.to_thread(
        get_latest_successful_import
    )

    days_since_import: float | None = None
    if latest_import and latest_import.get("finished_at"):
        days_since_import = (time.time() - float(latest_import["finished_at"])) / 86400.0

    providers: dict[str, bool] = {
        "gemini": _is_provider_configured("gemini"),
        "openai": _is_provider_configured("openai"),
        "claude": _is_provider_configured("claude"),
    }
    no_failover: bool = os.getenv("NO_FAILOVER", "false").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }

    poi_total: int = sum(poi_by_type.values())
    any_provider: bool = any(providers.values())
    alerts: list[dict[str, str]] = _build_alerts(
        {
            "poi_by_type": poi_by_type,
            "semantic_cache": cache_stats,
            "days_since_last_successful_import": days_since_import,
            "no_failover": no_failover,
            "any_provider_configured": any_provider,
        }
    )
    has_error_alert: bool = any(item["level"] == "error" for item in alerts)
    has_warning_alert: bool = any(item["level"] == "warning" for item in alerts)

    if poi_total == 0 or not any_provider or has_error_alert:
        overall_status: str = "down"
    elif has_warning_alert:
        overall_status = "degraded"
    else:
        overall_status = "ok"

    stats: dict[str, Any] = {
        "poi_total": poi_total,
        "poi_by_type": poi_by_type,
        "semantic_cache": cache_stats,
        "line_location_cache_valid": line_cache_valid,
        "latest_import": latest_import,
        "days_since_last_successful_import": days_since_import,
        "providers_configured": providers,
        "any_provider_configured": any_provider,
        "no_failover": no_failover,
        "open_data_sync_on_startup": os.getenv("OPEN_DATA_SYNC_ON_STARTUP", "false"),
        "open_data_sync_interval_minutes": os.getenv(
            "OPEN_DATA_SYNC_INTERVAL_MINUTES", "60"
        ),
        "import_job_running": _import_job_running,
        "recommendation_ready": poi_total > 0 and any_provider,
        "overall_status": overall_status,
    }
    stats["alerts"] = alerts
    return stats


@router.get("/health-check")
async def health_check() -> dict[str, Any]:
    """Run smoke checks against DB, line-bot, and providers."""
    from db import get_connection

    db_ok: bool = False
    try:
        def _ping_db() -> None:
            with get_connection() as connection:
                connection.execute("SELECT 1")

        await asyncio.to_thread(_ping_db)
        db_ok = True
    except Exception as exc:
        db_error: str = str(exc)
    else:
        db_error = ""

    line_bot_url: str = os.getenv("LINE_BOT_HEALTH_URL", "http://line-bot:8080/healthz")
    line_ok: bool = False
    line_status: int | None = None
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(line_bot_url)
            line_status = response.status_code
            line_ok = response.status_code == 200
    except Exception as exc:
        line_error: str = str(exc)
    else:
        line_error = ""

    return {
        "database_ok": db_ok,
        "database_error": db_error,
        "line_bot_ok": line_ok,
        "line_bot_status": line_status,
        "line_bot_error": line_error,
        "line_bot_url": line_bot_url,
    }


@router.get("/pois")
async def list_pois(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    type: str | None = Query(default=None, alias="type"),
    keyword: str | None = None,
    min_lat: float | None = None,
    max_lat: float | None = None,
    min_lng: float | None = None,
    max_lng: float | None = None,
    include_inactive: bool = False,
) -> dict[str, Any]:
    """List POIs with pagination and filters."""
    from poi_admin import list_pois as list_pois_query

    items, total = await asyncio.to_thread(
        list_pois_query,
        page=page,
        page_size=page_size,
        poi_type=type,
        keyword=keyword,
        min_lat=min_lat,
        max_lat=max_lat,
        min_lng=min_lng,
        max_lng=max_lng,
        include_inactive=include_inactive,
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/pois/{poi_id}")
async def get_poi(poi_id: int) -> dict[str, Any]:
    """Return one POI by id."""
    from poi_admin import get_poi_by_id

    poi: dict[str, Any] | None = await asyncio.to_thread(get_poi_by_id, poi_id)
    if poi is None:
        raise HTTPException(status_code=404, detail="POI not found.")
    maps_url: str = (
        f"https://www.google.com/maps/search/?api=1"
        f"&query={poi['latitude']},{poi['longitude']}"
    )
    return {**poi, "maps_url": maps_url}


@router.post("/pois", status_code=201)
async def create_poi(
    payload: PoiCreateRequest,
    actor: str = Depends(verify_admin_key),
) -> dict[str, Any]:
    """Create a new POI."""
    from poi_admin import create_poi as create_poi_record

    return await asyncio.to_thread(
        create_poi_record,
        name=payload.name,
        poi_type=payload.type,
        latitude=payload.latitude,
        longitude=payload.longitude,
        vibe_tags=payload.vibe_tags,
        description=payload.description or "No description available.",
        actor=actor,
    )


@router.patch("/pois/{poi_id}")
async def update_poi(
    poi_id: int,
    payload: PoiUpdateRequest,
    actor: str = Depends(verify_admin_key),
) -> dict[str, Any]:
    """Update an existing POI."""
    from poi_admin import update_poi as update_poi_record

    updated: dict[str, Any] | None = await asyncio.to_thread(
        update_poi_record,
        poi_id,
        name=payload.name,
        poi_type=payload.type,
        latitude=payload.latitude,
        longitude=payload.longitude,
        vibe_tags=payload.vibe_tags,
        description=payload.description,
        is_active=payload.is_active,
        actor=actor,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="POI not found.")
    return updated


@router.delete("/pois/{poi_id}")
async def delete_poi(
    poi_id: int,
    actor: str = Depends(verify_admin_key),
) -> dict[str, Any]:
    """Soft-delete a POI."""
    from poi_admin import soft_delete_poi

    deleted: dict[str, Any] | None = await asyncio.to_thread(
        soft_delete_poi, poi_id, actor
    )
    if deleted is None:
        raise HTTPException(status_code=404, detail="POI not found.")
    return deleted


@router.get("/import-runs")
async def get_import_runs(limit: int = Query(50, ge=1, le=200)) -> dict[str, Any]:
    """List recent open-data import runs."""
    from import_runs import list_import_runs

    runs: list[dict[str, Any]] = await asyncio.to_thread(list_import_runs, limit)
    return {"items": runs}


@router.get("/recommendation-logs")
async def list_recommendation_logs(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    status: str | None = Query(None),
    category: str | None = Query(None),
    source: str | None = Query(None),
) -> dict[str, Any]:
    """List recommendation request logs with optional filters."""
    from recommendation_logs import list_recommendation_logs as list_logs

    return await asyncio.to_thread(
        list_logs,
        limit=limit,
        offset=offset,
        status=status,
        category=category,
        source=source,
    )


@router.get("/recommendation-logs/{log_id}")
async def get_recommendation_log(log_id: int) -> dict[str, Any]:
    """Return one recommendation log by id."""
    from recommendation_logs import get_recommendation_log_by_id

    row: dict[str, Any] | None = await asyncio.to_thread(
        get_recommendation_log_by_id, log_id
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Recommendation log not found.")
    return row


@router.get("/import-runs/{run_id}")
async def get_import_run(run_id: int) -> dict[str, Any]:
    """Return one import run by id."""
    from import_runs import get_import_run_by_id

    run: dict[str, Any] | None = await asyncio.to_thread(get_import_run_by_id, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Import run not found.")
    return run


@router.post("/import-runs/dry-run")
async def import_dry_run() -> dict[str, Any]:
    """Preview open-data import without writing to database."""
    from crawler.import_open_data import dry_run_import_async

    return await dry_run_import_async()


def _run_import_background() -> None:
    """Execute import in background thread."""
    global _import_job_running
    from crawler.import_open_data import run_import_once

    try:
        run_import_once(triggered_by="admin")
    finally:
        _import_job_running = False


@router.post("/import-runs", status_code=202)
async def trigger_import(background_tasks: BackgroundTasks) -> dict[str, Any]:
    """Trigger open-data import asynchronously."""
    global _import_job_running
    if _import_job_running:
        raise HTTPException(status_code=409, detail="Import already in progress.")
    _import_job_running = True
    background_tasks.add_task(_run_import_background)
    from import_runs import get_latest_running_import

    await asyncio.sleep(0.05)
    running: dict[str, Any] | None = await asyncio.to_thread(get_latest_running_import)
    run_id: int | None = int(running["id"]) if running else None
    return {
        "status": "accepted",
        "message": "Import started.",
        "run_id": run_id,
    }


@router.get("/semantic-cache")
async def list_semantic_cache(limit: int = Query(100, ge=1, le=500)) -> dict[str, Any]:
    """List semantic cache entries."""
    return {
        "stats": cache_manager.get_stats(),
        "items": cache_manager.list_entries(limit=limit),
    }


@router.delete("/semantic-cache")
async def delete_semantic_cache(payload: SemanticCacheDeleteRequest) -> dict[str, Any]:
    """Delete semantic cache entries by filter or clear all."""
    if payload.clear_all:
        removed: int = cache_manager.clear_all()
        return {"removed": removed, "mode": "clear_all"}
    removed = cache_manager.delete_matching(
        keyword=payload.keyword,
        category=payload.category,
    )
    return {"removed": removed, "mode": "filter"}


@router.get("/line-location-cache")
async def list_line_location_cache(
    limit: int = Query(100, ge=1, le=500),
    include_expired: bool = False,
) -> dict[str, Any]:
    """List LINE location cache entries (masked user ids)."""
    from location_cache_admin import (
        count_valid_location_cache_entries,
        get_line_location_ttl_seconds,
        list_location_cache_entries,
    )

    items: list[dict[str, Any]] = await asyncio.to_thread(
        list_location_cache_entries,
        limit=limit,
        include_expired=include_expired,
    )
    valid_count: int = await asyncio.to_thread(count_valid_location_cache_entries)
    return {
        "ttl_seconds": get_line_location_ttl_seconds(),
        "valid_count": valid_count,
        "items": items,
    }


@router.delete("/line-location-cache")
async def delete_line_location_cache(
    payload: LineCacheDeleteRequest | None = None,
    purge_expired: bool = Query(False),
) -> dict[str, Any]:
    """Delete LINE location cache entries."""
    from location_cache_admin import (
        delete_location_cache_entry,
        purge_expired_location_cache_admin,
    )

    if purge_expired:
        removed: int = await asyncio.to_thread(purge_expired_location_cache_admin)
        return {"removed": removed, "mode": "purge_expired"}
    if payload is None or not payload.user_id_suffix:
        raise HTTPException(
            status_code=400,
            detail="Provide user_id_suffix or purge_expired=true.",
        )
    removed = await asyncio.to_thread(
        delete_location_cache_entry, payload.user_id_suffix
    )
    return {"removed": removed, "mode": "user_suffix"}


@router.get("/prompts")
async def list_prompts() -> dict[str, Any]:
    """List available prompt files."""
    if not PROMPTS_DIR.exists():
        return {"items": [], "active_prompt": "v1-recommend.txt"}
    files: list[str] = sorted(
        path.name for path in PROMPTS_DIR.iterdir() if path.suffix in {".txt", ".md"}
    )
    return {"items": files, "active_prompt": "v1-recommend.txt"}


@router.get("/prompts/{name}")
async def get_prompt(name: str) -> dict[str, Any]:
    """Return one prompt file contents."""
    safe_name: str = Path(name).name
    prompt_path: Path = PROMPTS_DIR / safe_name
    if not prompt_path.exists() or prompt_path.suffix not in {".txt", ".md"}:
        raise HTTPException(status_code=404, detail="Prompt not found.")
    return {"name": safe_name, "content": prompt_path.read_text(encoding="utf-8")}


@router.post("/debug/recommend")
async def debug_recommend(payload: DebugRecommendRequest) -> dict[str, Any]:
    """Run recommendation with debug metadata for admin playground."""
    from main import RecommendRequest, recommend

    request = RecommendRequest(
        latitude=payload.latitude,
        longitude=payload.longitude,
        weather=payload.weather,
        mood_vibe=payload.mood_vibe,
        category=payload.category,
        provider=payload.provider,
    )

    if not payload.skip_cache:
        response = await recommend(request, client_source="admin_debug")
        return {
            "response": response.model_dump(),
            "skip_cache": False,
        }

    from main import (
        build_provider_order,
        build_user_prompt,
        call_provider_with_timeout,
        compose_system_prompt,
        enrich_items_with_poi_location,
        load_system_prompt,
        parse_recommendation_items,
        resolve_candidate_pois,
        validate_items_with_candidates,
        build_provider,
    )

    candidate_pois, search_radius_km = await asyncio.to_thread(
        resolve_candidate_pois, request
    )
    debug_meta: dict[str, Any] = {
        "candidate_pool_size": len(candidate_pois),
        "search_radius_km": search_radius_km,
        "provider_order": build_provider_order(request.provider),
        "skip_cache": True,
    }
    if not candidate_pois:
        raise HTTPException(
            status_code=503,
            detail="No POI candidates available.",
        )

    base_system_prompt: str = load_system_prompt()
    system_prompt: str = compose_system_prompt(base_system_prompt, candidate_pois)
    user_prompt: str = build_user_prompt(request, search_radius_km=search_radius_km)
    last_error: str | None = None

    for provider_name in debug_meta["provider_order"]:
        try:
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
            debug_meta["provider_used"] = provider_name
            return {
                "response": {
                    "recommendations": [item.model_dump() for item in items],
                    "cached": False,
                },
                "debug": debug_meta,
            }
        except Exception as exc:
            last_error = f"{provider_name}: {type(exc).__name__} {exc}"
            debug_meta.setdefault("errors", []).append(last_error)

    raise HTTPException(
        status_code=503,
        detail=last_error or "All providers failed.",
    )


@router.post("/providers/test")
async def test_providers() -> dict[str, Any]:
    """Ping each configured LLM provider with a minimal request."""
    from main import build_provider, call_provider_with_timeout, load_system_prompt

    system_prompt: str = load_system_prompt()
    user_prompt: str = "Reply with JSON array: [{\"name\":\"test\",\"type\":\"EATS\",\"reason\":\"ok\",\"confidence_score\":0.5}]"
    results: list[dict[str, Any]] = []

    for provider_name in ("gemini", "openai", "claude"):
        if not _is_provider_configured(provider_name):
            results.append(
                {"provider": provider_name, "configured": False, "ok": False}
            )
            continue
        try:
            provider = build_provider(provider_name)
            await call_provider_with_timeout(
                provider=provider,
                user_prompt=user_prompt,
                system_prompt=system_prompt[:500],
                provider_name=provider_name,
            )
            results.append({"provider": provider_name, "configured": True, "ok": True})
        except Exception as exc:
            results.append(
                {
                    "provider": provider_name,
                    "configured": True,
                    "ok": False,
                    "error": str(exc),
                }
            )
    return {"results": results}


@router.get("/line-bot/info")
async def line_bot_info() -> dict[str, Any]:
    """Return LINE bot operational hints for admin."""
    gateway_port: str = os.getenv("PUBLIC_GATEWAY_PORT", "8088")
    channel_configured: bool = bool(
        os.getenv("LINE_CHANNEL_SECRET") and os.getenv("LINE_CHANNEL_ACCESS_TOKEN")
    )
    return {
        "webhook_path": "/callback",
        "suggested_webhook_url": f"https://<your-ngrok-host>/callback",
        "gateway_port": gateway_port,
        "line_channel_configured": channel_configured,
        "line_category_note": "LINE bot currently sends category=EATS only.",
        "rich_menu_script": "apps/line-bot/setup-rich-menu.py",
    }


@router.get("/entertainment/status")
async def entertainment_status() -> dict[str, Any]:
    """Return ENTERTAINMENT open-data pipeline status."""
    from crawler.import_open_data import resolve_open_data_urls
    from import_runs import get_latest_successful_import
    from poi_admin import count_pois_by_type

    counts: dict[str, int] = await asyncio.to_thread(count_pois_by_type)
    entertainment_count: int = counts.get("ENTERTAINMENT", 0)
    source_url: str = resolve_open_data_urls()["ENTERTAINMENT"]
    latest_import: dict[str, Any] | None = await asyncio.to_thread(
        get_latest_successful_import
    )
    dataset_ready: bool = entertainment_count > 0
    return {
        "poi_count": entertainment_count,
        "dataset_ready": dataset_ready,
        "source_url": source_url,
        "last_import": latest_import,
        "message": (
            "ENTERTAINMENT ingestion pipeline not yet connected to a dataset."
            if not dataset_ready
            else "ENTERTAINMENT POIs are available."
        ),
    }


class GoogleMapsLimitsUpdate(BaseModel):
    """Admin-editable Google Maps routing limits."""

    routing_enabled: bool | None = None
    daily_request_limit: int | None = Field(default=None, ge=0, le=100_000)
    daily_element_limit: int | None = Field(default=None, ge=0, le=1_000_000)
    monthly_element_limit: int | None = Field(default=None, ge=0, le=10_000_000)


class LlmLimitsUpdate(BaseModel):
    """Admin-editable per-provider LLM daily call caps."""

    gemini_daily_calls: int | None = Field(default=None, ge=0, le=1_000_000)
    openai_daily_calls: int | None = Field(default=None, ge=0, le=1_000_000)
    claude_daily_calls: int | None = Field(default=None, ge=0, le=1_000_000)


class ThirdPartyLimitsUpdateRequest(BaseModel):
    """Payload to update third-party API limits from admin UI."""

    google_maps: GoogleMapsLimitsUpdate | None = None
    llm: LlmLimitsUpdate | None = None


@router.get("/third-party-limits")
async def get_third_party_limits() -> dict[str, Any]:
    """Return third-party API limits and current UTC-day usage."""
    from third_party_limits import get_limits_snapshot

    return await asyncio.to_thread(get_limits_snapshot)


@router.put("/third-party-limits")
async def update_third_party_limits(
    payload: ThirdPartyLimitsUpdateRequest,
) -> dict[str, Any]:
    """Update third-party API limits (persisted in PostgreSQL)."""
    from third_party_limits import get_limits_snapshot, update_config

    google_payload: dict[str, Any] | None = None
    if payload.google_maps is not None:
        google_payload = payload.google_maps.model_dump(exclude_none=True)
    llm_payload: dict[str, Any] | None = None
    if payload.llm is not None:
        llm_payload = payload.llm.model_dump(exclude_none=True)

    def _apply() -> dict[str, Any]:
        update_config(google_maps=google_payload, llm=llm_payload)
        return get_limits_snapshot()

    return await asyncio.to_thread(_apply)


@router.get("/config")
async def get_config() -> dict[str, Any]:
    """Return read-only masked configuration summary."""
    database_url: str = os.getenv("DATABASE_URL", "")
    parsed = urlparse(database_url) if database_url else None
    db_host: str = (
        f"{parsed.hostname}:{parsed.port}" if parsed and parsed.hostname else "not_set"
    )
    return {
        "database_host": db_host,
        "no_failover": os.getenv("NO_FAILOVER", "false"),
        "gemini_api_key": _mask_secret(os.getenv("GEMINI_API_KEY")),
        "openai_api_key": _mask_secret(os.getenv("OPENAI_API_KEY")),
        "anthropic_api_key": _mask_secret(os.getenv("ANTHROPIC_API_KEY")),
        "open_data_sync_on_startup": os.getenv("OPEN_DATA_SYNC_ON_STARTUP", "false"),
        "open_data_sync_interval_minutes": os.getenv(
            "OPEN_DATA_SYNC_INTERVAL_MINUTES", "60"
        ),
        "line_location_cache_ttl_seconds": os.getenv(
            "LINE_LOCATION_CACHE_TTL_SECONDS", "7200"
        ),
        "public_gateway_port": os.getenv("PUBLIC_GATEWAY_PORT", "8088"),
        "next_public_api_url": os.getenv("NEXT_PUBLIC_API_URL", ""),
    }
