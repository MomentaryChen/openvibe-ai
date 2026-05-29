"""Create and bind a LINE rich menu for one-tap location sharing."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import requests

LOGGER: logging.Logger = logging.getLogger("openvibe.setup-rich-menu")
logging.basicConfig(level=logging.INFO)

RICH_MENU_IMAGE_PATH: Path = Path(__file__).resolve().parent / "rich-menu-default.png"
RICH_MENU_CREATE_URL: str = "https://api.line.me/v2/bot/richmenu"
RICH_MENU_LIST_URL: str = "https://api.line.me/v2/bot/richmenu/list"
RICH_MENU_DELETE_URL_TEMPLATE: str = "https://api.line.me/v2/bot/richmenu/{rich_menu_id}"
RICH_MENU_ALIAS_URL: str = "https://api.line.me/v2/bot/richmenu/alias"
RICH_MENU_SET_DEFAULT_URL_PREFIX: str = "https://api.line.me/v2/bot/user/all/richmenu"
RICH_MENU_IMAGE_URL_TEMPLATE: str = "https://api-data.line.me/v2/bot/richmenu/{rich_menu_id}/content"
RICH_MENU_ALIAS_ID: str = "openvibe-location-menu"
RICH_MENU_NAME: str = "openvibe-location-menu"
RICH_MENU_WIDTH: int = 2500
RICH_MENU_HEIGHT: int = 843


def _require_channel_access_token() -> str:
    """Return LINE channel access token from environment."""
    access_token: str | None = os.getenv("LINE_CHANNEL_ACCESS_TOKEN")
    if not access_token:
        raise RuntimeError("LINE_CHANNEL_ACCESS_TOKEN is required.")
    return access_token


def _build_headers(access_token: str) -> dict[str, str]:
    """Build authorization headers for LINE Messaging API calls."""
    return {"Authorization": f"Bearer {access_token}"}


def _generate_default_rich_menu_image(target_path: Path) -> Path:
    """Generate a full-width rich menu banner when no local asset exists.

    Args:
        target_path: Output PNG path (LINE requires 2500x843 for this layout).

    Returns:
        Path to the generated PNG file.

    Raises:
        RuntimeError: If Pillow is not installed.
    """
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        raise RuntimeError(
            "Pillow is required to generate rich-menu-default.png. "
            "Run: pip install -r apps/line-bot/requirements.txt"
        ) from exc

    image = Image.new("RGB", (RICH_MENU_WIDTH, RICH_MENU_HEIGHT), "#0F172A")
    draw = ImageDraw.Draw(image)
    for row in range(RICH_MENU_HEIGHT):
        ratio: float = row / max(RICH_MENU_HEIGHT - 1, 1)
        red: int = int(15 + (37 - 15) * ratio)
        green: int = int(23 + (99 - 23) * ratio)
        blue: int = int(42 + (235 - 42) * ratio)
        draw.line([(0, row), (RICH_MENU_WIDTH, row)], fill=(red, green, blue))

    title_font: ImageFont.ImageFont
    subtitle_font: ImageFont.ImageFont
    for font_path in (
        "C:/Windows/Fonts/msjhbd.ttc",
        "C:/Windows/Fonts/msjh.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    ):
        try:
            title_font = ImageFont.truetype(font_path, 96)
            subtitle_font = ImageFont.truetype(font_path, 48)
            break
        except OSError:
            continue
    else:
        title_font = ImageFont.load_default()
        subtitle_font = ImageFont.load_default()

    title: str = "一鍵鎖定目前位置"
    subtitle: str = "點一下 → 分享此位置 → 開始推薦"
    title_box = draw.textbbox((0, 0), title, font=title_font)
    subtitle_box = draw.textbbox((0, 0), subtitle, font=subtitle_font)
    title_width: int = title_box[2] - title_box[0]
    title_height: int = title_box[3] - title_box[1]
    subtitle_width: int = subtitle_box[2] - subtitle_box[0]
    subtitle_height: int = subtitle_box[3] - subtitle_box[1]
    block_height: int = title_height + 24 + subtitle_height
    top_y: int = (RICH_MENU_HEIGHT - block_height) // 2

    pin_radius: int = 28
    pin_x: int = (RICH_MENU_WIDTH - title_width) // 2 - pin_radius * 3
    pin_y: int = top_y + title_height // 2
    draw.ellipse(
        (
            pin_x - pin_radius,
            pin_y - pin_radius,
            pin_x + pin_radius,
            pin_y + pin_radius,
        ),
        fill="#F43F5E",
    )
    draw.polygon(
        [
            (pin_x, pin_y + pin_radius + 36),
            (pin_x - 18, pin_y + pin_radius - 4),
            (pin_x + 18, pin_y + pin_radius - 4),
        ],
        fill="#F43F5E",
    )

    draw.text(
        ((RICH_MENU_WIDTH - title_width) // 2, top_y),
        title,
        fill="#F8FAFC",
        font=title_font,
    )
    draw.text(
        ((RICH_MENU_WIDTH - subtitle_width) // 2, top_y + title_height + 24),
        subtitle,
        fill="#CBD5E1",
        font=subtitle_font,
    )

    target_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(target_path, "PNG")
    LOGGER.info("Generated rich menu image at %s", target_path)
    return target_path


def _ensure_rich_menu_image() -> Path:
    """Return existing or freshly generated rich menu image path."""
    if RICH_MENU_IMAGE_PATH.exists():
        return RICH_MENU_IMAGE_PATH
    return _generate_default_rich_menu_image(RICH_MENU_IMAGE_PATH)


def _build_rich_menu_payload() -> dict[str, object]:
    """Return a full-width rich menu payload with location action."""
    return {
        "size": {"width": RICH_MENU_WIDTH, "height": RICH_MENU_HEIGHT},
        "selected": True,
        "name": RICH_MENU_NAME,
        "chatBarText": "📍 一鍵鎖定目前位置",
        "areas": [
            {
                "bounds": {
                    "x": 0,
                    "y": 0,
                    "width": RICH_MENU_WIDTH,
                    "height": RICH_MENU_HEIGHT,
                },
                "action": {
                    "type": "location",
                    "label": "📍 一鍵鎖定目前位置",
                },
            }
        ],
    }


def _delete_rich_menu(access_token: str, rich_menu_id: str) -> None:
    """Delete one rich menu by identifier."""
    response = requests.delete(
        RICH_MENU_DELETE_URL_TEMPLATE.format(rich_menu_id=rich_menu_id),
        headers=_build_headers(access_token),
        timeout=15,
    )
    response.raise_for_status()


def _cleanup_previous_menus(access_token: str) -> None:
    """Remove prior menus with the same name to avoid duplicate defaults."""
    response = requests.get(
        RICH_MENU_LIST_URL,
        headers=_build_headers(access_token),
        timeout=15,
    )
    response.raise_for_status()
    menus: list[dict[str, object]] = response.json().get("richmenus", [])
    for menu in menus:
        if menu.get("name") != RICH_MENU_NAME:
            continue
        rich_menu_id: str | None = menu.get("richMenuId")  # type: ignore[assignment]
        if not rich_menu_id:
            continue
        _delete_rich_menu(access_token, str(rich_menu_id))
        LOGGER.info("Deleted previous rich menu %s", rich_menu_id)


def _create_rich_menu(access_token: str) -> str:
    """Create rich menu and return richMenuId."""
    response = requests.post(
        RICH_MENU_CREATE_URL,
        headers={
            **_build_headers(access_token),
            "Content-Type": "application/json",
        },
        data=json.dumps(_build_rich_menu_payload()),
        timeout=15,
    )
    response.raise_for_status()
    body: dict[str, str] = response.json()
    rich_menu_id: str | None = body.get("richMenuId")
    if not rich_menu_id:
        raise RuntimeError("LINE API did not return richMenuId.")
    return rich_menu_id


def _upload_rich_menu_image(access_token: str, rich_menu_id: str) -> None:
    """Upload rich menu image (generates default asset when missing)."""
    image_path: Path = _ensure_rich_menu_image()
    response = requests.post(
        RICH_MENU_IMAGE_URL_TEMPLATE.format(rich_menu_id=rich_menu_id),
        headers={
            **_build_headers(access_token),
            "Content-Type": "image/png",
        },
        data=image_path.read_bytes(),
        timeout=15,
    )
    response.raise_for_status()


def _upsert_alias(access_token: str, rich_menu_id: str) -> None:
    """Create rich menu alias; fallback to update if alias already exists."""
    response = requests.post(
        RICH_MENU_ALIAS_URL,
        headers={
            **_build_headers(access_token),
            "Content-Type": "application/json",
        },
        data=json.dumps(
            {"richMenuAliasId": RICH_MENU_ALIAS_ID, "richMenuId": rich_menu_id}
        ),
        timeout=15,
    )
    if response.status_code in {409, 400}:
        update_url: str = f"{RICH_MENU_ALIAS_URL}/{RICH_MENU_ALIAS_ID}"
        update_response = requests.post(
            update_url,
            headers={
                **_build_headers(access_token),
                "Content-Type": "application/json",
            },
            data=json.dumps({"richMenuId": rich_menu_id}),
            timeout=15,
        )
        update_response.raise_for_status()
        return
    response.raise_for_status()


def _set_default_rich_menu(access_token: str, rich_menu_id: str) -> None:
    """Bind rich menu to all users as default menu."""
    response = requests.post(
        f"{RICH_MENU_SET_DEFAULT_URL_PREFIX}/{rich_menu_id}",
        headers=_build_headers(access_token),
        timeout=15,
    )
    response.raise_for_status()


def main() -> None:
    """Create, alias, and set default rich menu for the bot."""
    access_token: str = _require_channel_access_token()
    _cleanup_previous_menus(access_token)
    rich_menu_id: str = _create_rich_menu(access_token)
    _upload_rich_menu_image(access_token, rich_menu_id)
    _upsert_alias(access_token, rich_menu_id)
    _set_default_rich_menu(access_token, rich_menu_id)
    print(f"Rich menu ready: {rich_menu_id}")
    image_path: Path = _ensure_rich_menu_image()
    print(f"Alias: {RICH_MENU_ALIAS_ID} | Image: {image_path}")


if __name__ == "__main__":
    main()
