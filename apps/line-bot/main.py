"""LINE Bot webhook microservice for openvibe-ai."""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.webhook import WebhookParser

LOGGER: logging.Logger = logging.getLogger("openvibe.line-bot")
logging.basicConfig(level=logging.INFO)

LOCATION_CACHE_TTL_SECONDS: int = int(
    os.getenv("LINE_LOCATION_CACHE_TTL_SECONDS", str(2 * 60 * 60))
)
DATABASE_DIR: Path = Path(__file__).resolve().parents[2] / "packages" / "database"
if str(DATABASE_DIR) not in sys.path:
    sys.path.append(str(DATABASE_DIR))

from db import init_database
from location_cache import (
    get_cached_location,
    purge_expired_location_cache,
    set_location_cache,
)

AI_ENGINE_URL: str = os.getenv(
    "AI_ENGINE_URL",
    "http://backend:8000/api/v1/recommend",
)
LINE_CHANNEL_SECRET: str | None = os.getenv("LINE_CHANNEL_SECRET")
LINE_CHANNEL_ACCESS_TOKEN: str | None = os.getenv("LINE_CHANNEL_ACCESS_TOKEN")
LOCATION_SHARE_KEYWORDS: frozenset[str] = frozenset(
    {
        "分享位置",
        "分享目前位置",
        "定位",
        "位置",
        "location",
        "📍",
        "📍 一鍵鎖定目前位置",
        "📍 分享目前位置",
    }
)


@dataclass(slots=True)
class UserLocationState:
    """In-memory location cache for one LINE user."""

    latitude: float
    longitude: float
    updated_at: float


app: FastAPI = FastAPI(title="openvibe-line-bot", version="0.1.0")
location_cache: dict[str, UserLocationState] = {}
cache_lock: asyncio.Lock = asyncio.Lock()


def _get_cached_location(user_id: str) -> UserLocationState | None:
    """Return cached location if not expired by TTL policy."""
    cached = get_cached_location(user_id, ttl_seconds=LOCATION_CACHE_TTL_SECONDS)
    if cached is None:
        return None
    return UserLocationState(
        latitude=cached.latitude,
        longitude=cached.longitude,
        updated_at=cached.updated_at,
    )


def _cache_ttl_hours_label() -> str:
    """Return human-readable TTL label for user-facing copy."""
    hours: float = LOCATION_CACHE_TTL_SECONDS / 3600
    if hours == int(hours):
        return f"{int(hours)} 小時"
    return f"{hours:.1f} 小時"


async def _resolve_user_location(user_id: str) -> tuple[UserLocationState | None, bool]:
    """Resolve location from memory cache, then durable PostgreSQL cache.

    Args:
        user_id: LINE user identifier.

    Returns:
        A tuple of (location state or None, whether result came from cache reuse).
    """
    now: float = time.time()
    from_memory: bool = False
    async with cache_lock:
        location: UserLocationState | None = location_cache.get(user_id)
        if location is not None:
            from_memory = True
        if location and location.updated_at < now - LOCATION_CACHE_TTL_SECONDS:
            location_cache.pop(user_id, None)
            location = None
            from_memory = False

    if location is not None:
        return location, from_memory

    location = await asyncio.to_thread(_get_cached_location, user_id)
    if location is None:
        return None, False

    async with cache_lock:
        location_cache[user_id] = location
    return location, True


def _build_location_quick_reply(label: str) -> dict[str, Any]:
    """Build Quick Reply items for native LINE location sharing.

    Args:
        label: Button label shown above the chat input.

    Returns:
        Quick Reply object for LINE message payloads.
    """
    return {
        "items": [
            {
                "type": "action",
                "action": {
                    "type": "location",
                    "label": label,
                },
            }
        ]
    }


def _build_location_share_flex_message(intro_text: str) -> dict[str, Any]:
    """Build one Flex card with guidance and a Quick Reply location button.

    LINE only allows ``location`` actions on Quick Reply (not Flex buttons), so the
    share control is attached to this single Flex message.

    Args:
        intro_text: Guidance shown inside the card body.

    Returns:
        LINE Flex message payload with location Quick Reply.
    """
    return {
        "type": "flex",
        "altText": "請分享目前位置",
        "contents": {
            "type": "bubble",
            "size": "mega",
            "hero": {
                "type": "box",
                "layout": "vertical",
                "paddingAll": "20px",
                "backgroundColor": "#1D4ED8",
                "contents": [
                    {
                        "type": "text",
                        "text": "OPENVIBE AI",
                        "size": "xs",
                        "weight": "bold",
                        "color": "#BFDBFE",
                    },
                    {
                        "type": "text",
                        "text": "分享你的目前位置",
                        "size": "xl",
                        "weight": "bold",
                        "color": "#FFFFFF",
                        "margin": "md",
                    },
                ],
            },
            "body": {
                "type": "box",
                "layout": "vertical",
                "spacing": "md",
                "contents": [
                    {
                        "type": "text",
                        "text": intro_text,
                        "wrap": True,
                        "size": "sm",
                        "color": "#0F172A",
                    },
                    {
                        "type": "text",
                        "text": (
                            "請點輸入框上方「📍 分享目前位置」按鈕，"
                            "或下方圖文選單「📍 一鍵鎖定目前位置」。"
                        ),
                        "wrap": True,
                        "size": "sm",
                        "color": "#64748B",
                    },
                ],
            },
        },
        "quickReply": _build_location_quick_reply("📍 分享目前位置"),
    }


async def _prompt_location_share(reply_token: str, intro_text: str) -> None:
    """Reply with one Flex card and a native LINE location Quick Reply button.

    Args:
        reply_token: LINE event reply token.
        intro_text: Short guidance shown inside the card.
    """
    await _reply_message(
        reply_token=reply_token,
        messages=[_build_location_share_flex_message(intro_text)],
    )


async def _require_user_location(
    user_id: str,
    reply_token: str,
    intro_text: str,
) -> UserLocationState | None:
    """Return user location or prompt with in-chat location share controls.

    Args:
        user_id: LINE user identifier.
        reply_token: LINE event reply token.
        intro_text: Guidance shown when location is missing.

    Returns:
        Cached location state, or None after prompting the user to share location.
    """
    location, _ = await _resolve_user_location(user_id)
    if location is None:
        await _prompt_location_share(reply_token=reply_token, intro_text=intro_text)
    return location


async def _cache_location_for_user(
    user_id: str,
    latitude: float,
    longitude: float,
) -> None:
    """Persist one user's coordinates in memory and PostgreSQL cache."""
    now: float = time.time()
    async with cache_lock:
        location_cache[user_id] = UserLocationState(
            latitude=latitude,
            longitude=longitude,
            updated_at=now,
        )
    await asyncio.to_thread(
        set_location_cache,
        user_id,
        latitude,
        longitude,
        now,
    )


def _require_line_configuration() -> tuple[str, str]:
    """Return required LINE credentials from environment.

    Returns:
        A tuple of channel secret and channel access token.

    Raises:
        HTTPException: If one or more LINE credentials are missing.
    """
    if not LINE_CHANNEL_SECRET or not LINE_CHANNEL_ACCESS_TOKEN:
        raise HTTPException(
            status_code=500,
            detail="LINE bot credentials are not configured.",
        )
    return LINE_CHANNEL_SECRET, LINE_CHANNEL_ACCESS_TOKEN


def _build_flex_message(recommendations: list[dict[str, Any]]) -> dict[str, Any]:
    """Build a LINE Flex carousel with all recommendation details in-card.

    Args:
        recommendations: List of recommendation objects from ai-engine.

    Returns:
        LINE Flex message payload.
    """
    bubbles: list[dict[str, Any]] = []
    for item in recommendations[:3]:
        name: str = str(item.get("name", "推薦地點"))
        reason: str = str(item.get("reason", "這個地點符合你現在的狀態。"))
        poi_type: str = str(item.get("type", "EATS"))
        score: float = float(item.get("confidence_score", 0.7))

        hero_contents: list[dict[str, Any]] = [
            {
                "type": "text",
                "text": "OPENVIBE AI",
                "size": "xs",
                "weight": "bold",
                "color": "#A5B4FC",
            },
            {
                "type": "text",
                "text": name,
                "wrap": True,
                "margin": "md",
                "size": "xl",
                "weight": "bold",
                "color": "#F8FAFC",
            },
        ]

        body_contents: list[dict[str, Any]] = [
            {
                "type": "box",
                "layout": "baseline",
                "contents": [
                    {
                        "type": "text",
                        "text": "氛圍標籤",
                        "size": "sm",
                        "color": "#64748B",
                        "flex": 3,
                    },
                    {
                        "type": "text",
                        "text": poi_type,
                        "size": "sm",
                        "weight": "bold",
                        "color": "#0F172A",
                        "flex": 5,
                        "wrap": True,
                    },
                ],
            },
            {
                "type": "box",
                "layout": "baseline",
                "contents": [
                    {
                        "type": "text",
                        "text": "匹配度",
                        "size": "sm",
                        "color": "#64748B",
                        "flex": 3,
                    },
                    {
                        "type": "text",
                        "text": f"{round(score * 100)}%",
                        "size": "sm",
                        "weight": "bold",
                        "color": "#E11D48",
                        "flex": 5,
                    },
                ],
            },
            {
                "type": "text",
                "text": "推薦理由",
                "size": "sm",
                "weight": "bold",
                "color": "#334155",
                "margin": "md",
            },
            {
                "type": "text",
                "text": reason,
                "size": "sm",
                "wrap": True,
                "color": "#0F172A",
            },
        ]

        bubbles.append(
            {
                "type": "bubble",
                "size": "mega",
                "hero": {
                    "type": "box",
                    "layout": "vertical",
                    "paddingAll": "16px",
                    "backgroundColor": "#0F172A",
                    "contents": hero_contents,
                },
                "body": {
                    "type": "box",
                    "layout": "vertical",
                    "spacing": "md",
                    "contents": body_contents,
                },
            }
        )

    return {
        "type": "flex",
        "altText": "openvibe-ai 給你的即時推薦",
        "contents": {
            "type": "carousel",
            "contents": bubbles,
        },
        "quickReply": _build_location_quick_reply("📍 更新目前位置"),
    }


async def _reply_message(reply_token: str, messages: list[dict[str, Any]]) -> None:
    """Send reply message to LINE reply API.

    Args:
        reply_token: LINE event reply token.
        messages: Message payload list.
    """
    _, channel_access_token = _require_line_configuration()
    api_url: str = "https://api.line.me/v2/bot/message/reply"
    headers: dict[str, str] = {
        "Authorization": f"Bearer {channel_access_token}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {"replyToken": reply_token, "messages": messages}
    async with httpx.AsyncClient(timeout=12.0) as client:
        response: httpx.Response = await client.post(
            api_url,
            headers=headers,
            json=payload,
        )
        if response.status_code >= 400:
            LOGGER.error(
                "LINE reply API failed status=%s body=%s",
                response.status_code,
                response.text,
            )
        response.raise_for_status()


async def _call_recommend_api(latitude: float, longitude: float, mood_vibe: str) -> list[dict[str, Any]]:
    """Call openvibe ai-engine recommendation endpoint.

    Args:
        latitude: User location latitude.
        longitude: User location longitude.
        mood_vibe: User free-form mood text.

    Returns:
        Recommendation list from ai-engine.

    Raises:
        HTTPException: If ai-engine call fails or response is invalid.
    """
    payload: dict[str, Any] = {
        "latitude": latitude,
        "longitude": longitude,
        "weather": "unknown",
        "mood_vibe": mood_vibe,
        "category": "EATS",
        "provider": "gmini",
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        try:
            response: httpx.Response = await client.post(
                AI_ENGINE_URL,
                json=payload,
                headers={"X-Client-Source": "line"},
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            LOGGER.exception("Failed to call ai-engine recommend API.")
            raise HTTPException(
                status_code=502,
                detail="Unable to fetch recommendations from ai-engine.",
            ) from exc

    body: dict[str, Any] = response.json()
    recommendations: list[dict[str, Any]] = body.get("recommendations", [])
    if not recommendations:
        raise HTTPException(
            status_code=502,
            detail="ai-engine returned empty recommendations.",
        )
    return recommendations


def _build_location_confirmed_flex_message(
    hero_title: str,
    body_text: str,
) -> dict[str, Any]:
    """Build Flex card shown after user shares or updates their location.

    Args:
        hero_title: Headline on the confirmation card.
        body_text: Guidance shown in the card body.

    Returns:
        LINE Flex message payload.
    """
    return {
        "type": "flex",
        "altText": hero_title,
        "contents": {
            "type": "bubble",
            "size": "mega",
            "hero": {
                "type": "box",
                "layout": "vertical",
                "paddingAll": "20px",
                "backgroundColor": "#059669",
                "contents": [
                    {
                        "type": "text",
                        "text": "OPENVIBE AI",
                        "size": "xs",
                        "weight": "bold",
                        "color": "#A7F3D0",
                    },
                    {
                        "type": "text",
                        "text": hero_title,
                        "size": "xl",
                        "weight": "bold",
                        "color": "#FFFFFF",
                        "margin": "md",
                        "wrap": True,
                    },
                ],
            },
            "body": {
                "type": "box",
                "layout": "vertical",
                "spacing": "md",
                "contents": [
                    {
                        "type": "text",
                        "text": body_text,
                        "wrap": True,
                        "size": "sm",
                        "color": "#0F172A",
                    }
                ],
            },
        },
    }


async def _handle_location_message(user_id: str, reply_token: str, message: dict[str, Any]) -> None:
    """Handle incoming LINE location message and cache user coordinates.

    Re-sharing within ``LINE_LOCATION_CACHE_TTL_SECONDS`` overwrites the cached
    coordinates and resets the TTL window from the latest share time.

    Args:
        user_id: LINE user identifier.
        reply_token: LINE reply token.
        message: Message payload from webhook event.
    """
    latitude: float = float(message["latitude"])
    longitude: float = float(message["longitude"])
    previous_location, _ = await _resolve_user_location(user_id)

    await _cache_location_for_user(
        user_id=user_id,
        latitude=latitude,
        longitude=longitude,
    )

    ttl_label: str = _cache_ttl_hours_label()
    mood_hint: str = (
        "請告訴我你當下的模糊心情或氛圍"
        "（例如：加班好累想吃熱湯、想去微醺放鬆的 Bar）。"
    )

    if previous_location is not None:
        hero_title: str = "已更新目前位置"
        body_text: str = (
            f"已改用你剛分享的新位置，並重新計算 {ttl_label} 有效期。"
            f"{ttl_label}內傳心情即可，不必再分享位置，除非你又移動了。"
            f"{mood_hint}"
        )
        LOGGER.info(
            "Location updated user_id=%s old_lat=%.5f old_lng=%.5f new_lat=%.5f new_lng=%.5f",
            user_id,
            previous_location.latitude,
            previous_location.longitude,
            latitude,
            longitude,
        )
    else:
        hero_title = "已鎖定目前位置"
        body_text = (
            f"{ttl_label}內會自動沿用，續攤不用再傳。{mood_hint}"
        )

    await _reply_message(
        reply_token=reply_token,
        messages=[_build_location_confirmed_flex_message(hero_title, body_text)],
    )


async def _handle_text_message(user_id: str, reply_token: str, mood_vibe: str) -> None:
    """Handle incoming text message and return recommendation Flex messages.

    Args:
        user_id: LINE user identifier.
        reply_token: LINE reply token.
        mood_vibe: User input text as mood prompt.
    """
    location, cache_hit = await _resolve_user_location(user_id)
    cache_age_minutes: float | None = None
    if location is not None:
        cache_age_minutes = (time.time() - location.updated_at) / 60
    LOGGER.info(
        "Handling text message user_id=%s has_location=%s cache_hit=%s "
        "cache_age_minutes=%s mood_vibe=%s",
        user_id,
        location is not None,
        cache_hit,
        round(cache_age_minutes, 1) if cache_age_minutes is not None else None,
        mood_vibe,
    )

    if location is None:
        await _prompt_location_share(
            reply_token=reply_token,
            intro_text=(
                "位置是必填欄位，請先分享目前位置，我才能繼續幫你推薦。"
                "請在卡片下方點「📍 分享目前位置」，或使用圖文選單。"
            ),
        )
        return

    recommendations = await _call_recommend_api(
        latitude=location.latitude,
        longitude=location.longitude,
        mood_vibe=mood_vibe,
    )
    LOGGER.info(
        "Recommendation success user_id=%s cache_hit=%s lat=%.5f lng=%.5f",
        user_id,
        cache_hit,
        location.latitude,
        location.longitude,
    )
    messages: list[dict[str, Any]] = []
    if cache_hit and cache_age_minutes is not None and cache_age_minutes >= 1:
        messages.append(
            {
                "type": "text",
                "text": (
                    f"沿用您 {int(cache_age_minutes)} 分鐘前分享的位置，"
                    "直接為你搜尋續攤靈感中…"
                    "若已移動，可點輸入框上方「📍 更新目前位置」。"
                ),
            },
        )
    messages.append(_build_flex_message(recommendations))

    await _reply_message(reply_token=reply_token, messages=messages)


async def _handle_follow_event(reply_token: str) -> None:
    """Welcome new friends and point them to the location rich menu.

    Args:
        reply_token: LINE event reply token.
    """
    await _prompt_location_share(
        reply_token=reply_token,
        intro_text=(
            "歡迎來到 openvibe-ai！我是你的城市 vibe 推薦助手。\n\n"
            "請先分享目前位置，接著用文字描述心情（例如：加班好累想吃熱湯）。"
            "推薦結果會直接在聊天室內顯示。"
        ),
    )


async def _process_event(event: dict[str, Any]) -> None:
    """Process one LINE webhook event asynchronously.

    Args:
        event: One event object from LINE webhook payload.
    """
    event_type: str = str(event.get("type", ""))
    reply_token: str | None = event.get("replyToken")

    if event_type == "follow" and reply_token:
        try:
            await _handle_follow_event(reply_token=reply_token)
        except Exception:
            LOGGER.exception("Follow event handling failed.")
        return

    if event_type != "message":
        return

    source: dict[str, Any] = event.get("source", {})
    user_id: str | None = source.get("userId")
    reply_token: str | None = event.get("replyToken")
    message: dict[str, Any] = event.get("message", {})
    message_type: str = str(message.get("type", ""))
    LOGGER.info(
        "Processing event type=%s source_type=%s user_id=%s",
        message_type,
        source.get("type", "unknown"),
        user_id if user_id else "missing",
    )

    if not user_id or not reply_token:
        LOGGER.warning("Skip event due to missing user_id or reply_token.")
        return

    try:
        if message_type == "location":
            await _handle_location_message(
                user_id=user_id,
                reply_token=reply_token,
                message=message,
            )
            return

        if message_type != "text":
            has_location = await _require_user_location(
                user_id=user_id,
                reply_token=reply_token,
                intro_text=(
                    "請先分享目前位置，我才能幫你推薦。"
                    "點下方按鈕即可開啟 LINE 定位並傳送。"
                ),
            )
            if has_location is not None:
                await _reply_message(
                    reply_token=reply_token,
                    messages=[
                        {
                            "type": "text",
                            "text": "請用文字描述你的心情（例如：加班好累想吃熱湯）。",
                        }
                    ],
                )
            return

        mood_vibe: str = str(message.get("text", "")).strip()
        if not mood_vibe:
            has_location = await _require_user_location(
                user_id=user_id,
                reply_token=reply_token,
                intro_text=(
                    "請先分享目前位置，再告訴我你的心情。"
                    "點下方按鈕即可開啟 LINE 定位並傳送。"
                ),
            )
            if has_location is not None:
                await _reply_message(
                    reply_token=reply_token,
                    messages=[
                        {
                            "type": "text",
                            "text": "請輸入一段心情描述，我就能幫你找地方。",
                        }
                    ],
                )
            return

        if mood_vibe.lower() in LOCATION_SHARE_KEYWORDS or mood_vibe in LOCATION_SHARE_KEYWORDS:
            await _prompt_location_share(
                reply_token=reply_token,
                intro_text="點下方按鈕開啟 LINE 定位並傳送目前位置給我。",
            )
            return

        await _handle_text_message(
            user_id=user_id,
            reply_token=reply_token,
            mood_vibe=mood_vibe,
        )
    except Exception:
        LOGGER.exception("Event handling failed user_id=%s type=%s", user_id, message_type)
        try:
            has_location = await _require_user_location(
                user_id=user_id,
                reply_token=reply_token,
                intro_text=(
                    "我剛剛有點忙不過來。請先分享目前位置，"
                    "點下方按鈕即可開啟 LINE 定位並傳送，再描述心情。"
                ),
            )
            if has_location is not None:
                await _reply_message(
                    reply_token=reply_token,
                    messages=[
                        {
                            "type": "text",
                            "text": "我剛剛有點忙不過來，請稍後再試一次。",
                        }
                    ],
                )
        except Exception:
            LOGGER.exception("Failed to send fallback reply user_id=%s", user_id)


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


@app.on_event("startup")
async def startup() -> None:
    """Initialize PostgreSQL tables for LINE location cache."""
    await asyncio.to_thread(init_database)
    purged_rows: int = await asyncio.to_thread(
        purge_expired_location_cache,
        LOCATION_CACHE_TTL_SECONDS,
    )
    LOGGER.info(
        "LINE location cache ready ttl_seconds=%d purged_rows=%d",
        LOCATION_CACHE_TTL_SECONDS,
        purged_rows,
    )


@app.post("/callback")
async def callback(
    request: Request,
    x_line_signature: str = Header(default="", alias="X-Line-Signature"),
) -> dict[str, str]:
    """Receive LINE webhook events with signature verification.

    Args:
        request: FastAPI request object.
        x_line_signature: Signature from LINE header.

    Returns:
        Accepted result after processing events.

    Raises:
        HTTPException: If signature is invalid or event processing fails.
    """
    channel_secret, _ = _require_line_configuration()
    body: bytes = await request.body()
    parser: WebhookParser = WebhookParser(channel_secret)
    try:
        parser.parse(body.decode("utf-8"), x_line_signature)
    except InvalidSignatureError as exc:
        raise HTTPException(status_code=400, detail="Invalid LINE signature.") from exc

    payload: dict[str, Any] = await request.json()
    events: list[dict[str, Any]] = payload.get("events", [])
    LOGGER.info("Received LINE webhook events=%d", len(events))

    for event in events:
        asyncio.create_task(_process_event(event))

    return {"status": "ok"}
