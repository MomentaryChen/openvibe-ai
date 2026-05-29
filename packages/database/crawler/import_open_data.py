"""Import Taiwan open data into PostgreSQL POI table."""

from __future__ import annotations

import asyncio
import json
import csv
import logging
import os
import re
import time
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import httpx
import sys

CURRENT_DIR: Path = Path(__file__).resolve().parent
DATABASE_DIR: Path = CURRENT_DIR.parent
if str(DATABASE_DIR) not in sys.path:
    sys.path.append(str(DATABASE_DIR))

from db import get_connection, init_database, load_env_file
from import_runs import create_import_run, finish_import_run
from poi_admin import count_active_pois

LOGGER: logging.Logger = logging.getLogger("openvibe.import-open-data")

PoiType = Literal["EATS", "ENTERTAINMENT"]

# Standard Open Data JSON endpoints (Taiwan Tourism V1.0 XML_Head format).
_DEFAULT_EATS_URL: str = (
    "https://media.taiwan.net.tw/XMLReleaseALL_public/restaurant_C_f.json"
)
# Bulk scenic/attraction JSON is not published on XMLReleaseALL_public; activities
# share the same schema (Name, Py, Px, Description) and fit ENTERTAINMENT use cases.
_DEFAULT_ENTERTAINMENT_URL: str = (
    "https://media.taiwan.net.tw/XMLReleaseALL_public/activity_C_f.json"
)
# Backward-compatible alias for EATS-only scripts.
OPEN_DATA_URL: str = _DEFAULT_EATS_URL
# Example CSV endpoint placeholder for other government datasets.
OPEN_DATA_CSV_URL: str = "https://example.gov.tw/opendata/taipei-restaurants.csv"


def _env_url(name: str, default: str) -> str:
    """Resolve an open-data URL from environment with a documented default.

    Args:
        name: Environment variable name.
        default: Fallback URL when unset.

    Returns:
        Trimmed URL string.
    """
    raw: str = os.getenv(name, "").strip()
    return raw or default


def resolve_open_data_urls() -> dict[PoiType, str]:
    """Return configured open-data URLs for each POI type.

    ``OPEN_DATA_URL`` remains an alias for ``OPEN_DATA_EATS_URL``.

    Returns:
        Mapping of POI type to download URL.
    """
    eats_url: str = _env_url(
        "OPEN_DATA_EATS_URL",
        _env_url("OPEN_DATA_URL", _DEFAULT_EATS_URL),
    )
    entertainment_url: str = _env_url(
        "OPEN_DATA_ENTERTAINMENT_URL",
        _DEFAULT_ENTERTAINMENT_URL,
    )
    return {
        "EATS": eats_url,
        "ENTERTAINMENT": entertainment_url,
    }


def _should_verify_tls() -> bool:
    """Return whether HTTPS TLS certificates should be verified.

    Reads OPEN_DATA_ALLOW_INSECURE_TLS from environment. When set to a truthy
    value (1/true/yes/on), TLS verification is disabled for troubleshooting.
    """
    insecure_raw: str = os.getenv("OPEN_DATA_ALLOW_INSECURE_TLS", "").strip().lower()
    insecure_enabled: bool = insecure_raw in {"1", "true", "yes", "on"}
    return not insecure_enabled


def _is_tls_certificate_error(exc: httpx.ConnectError) -> bool:
    """Return whether a connect error is caused by TLS certificate validation."""
    message: str = str(exc).lower()
    return "certificate" in message or "ssl" in message


def _assign_vibe_tags(name: str, desc: str) -> list[str]:
    """Classify EATS vibe tags from POI name/description with keyword rules.

    Args:
        name: POI name.
        desc: POI description.

    Returns:
        Ordered, deduplicated vibe tags. Falls back to default tags.
    """
    text: str = f"{name} {desc}".lower()
    tags: list[str] = []

    if any(keyword in text for keyword in ("鍋", "麻辣", "夜市", "燒烤", "熱炒")):
        tags.extend(["深夜", "重口味", "熱湯", "聚餐"])
    if any(keyword in text for keyword in ("咖啡", "cafe", "茶", "甜點", "下午茶")):
        tags.extend(["放鬆", "下午茶", "適合聊天", "雨天備案"])
    if any(keyword in text for keyword in ("餐酒", "bar", "居酒屋")):
        tags.extend(["微醺", "深夜", "放鬆"])

    if not tags:
        tags = ["在地美食", "日常"]
    return list(dict.fromkeys(tags))


def _assign_entertainment_vibe_tags(name: str, desc: str) -> list[str]:
    """Classify ENTERTAINMENT vibe tags from POI name/description.

    Args:
        name: POI name.
        desc: POI description.

    Returns:
        Ordered, deduplicated vibe tags. Falls back to default tags.
    """
    text: str = f"{name} {desc}".lower()
    tags: list[str] = []

    if any(keyword in text for keyword in ("博物", "美術", "展覽", "gallery", "museum")):
        tags.extend(["室內", "雨天備案", "文化"])
    if any(keyword in text for keyword in ("商場", "百貨", "購物", "mall")):
        tags.extend(["室內", "雨天備案", "逛街"])
    if any(keyword in text for keyword in ("親子", "兒童", "樂園", "kid")):
        tags.extend(["親子", "家庭"])
    if any(
        keyword in text
        for keyword in ("酒吧", "bar", "live", "ktv", "夜店", "居酒", "餐酒")
    ):
        tags.extend(["夜生活", "微醺", "深夜"])
    if any(
        keyword in text
        for keyword in ("電影", "cinema", "劇院", "表演", "音樂", "演唱")
    ):
        tags.extend(["娛樂", "室內", "雨天備案"])
    if any(
        keyword in text
        for keyword in ("步道", "國家公園", "森林", "溫泉", "海邊", "登山", "戶外")
    ):
        tags.extend(["戶外", "自然", "放鬆"])
    if any(keyword in text for keyword in ("夜市", "市集", "嘉年華", "祭典", "活動")):
        tags.extend(["熱鬧", "在地體驗"])

    if not tags:
        tags = ["在地體驗", "休閒"]
    return list(dict.fromkeys(tags))


def parse_lat_lng(raw_lat: Any, raw_lng: Any) -> tuple[float, float] | None:
    """Parse and validate latitude/longitude fields from open data row.

    Args:
        raw_lat: Raw latitude value.
        raw_lng: Raw longitude value.

    Returns:
        Parsed coordinate tuple, or None when invalid.
    """
    try:
        latitude: float = float(raw_lat)
        longitude: float = float(raw_lng)
    except (TypeError, ValueError):
        return None
    if not (-90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0):
        return None
    return latitude, longitude


def normalize_description(text: str) -> str:
    """Normalize open data description into compact plain text.

    Args:
        text: Raw description text.

    Returns:
        Sanitized description string.
    """
    collapsed: str = re.sub(r"\s+", " ", text or "").strip()
    return collapsed or "No description available."


def _record_description(record: dict[str, Any]) -> str:
    """Build a plain-text description from V1.0 open-data fields.

    Args:
        record: Raw open-data record.

    Returns:
        Normalized description string.
    """
    parts: list[str] = []
    for key in ("Description", "Toldescribe", "Location", "Add"):
        value: str = str(record.get(key) or "").strip()
        if value and value not in parts:
            parts.append(value)
    return normalize_description(" ".join(parts))


async def _download_open_data(url: str) -> tuple[str, str]:
    """Download open-data payload asynchronously.

    Taiwan open-data endpoints may use legacy certificates that fail strict
    OpenSSL checks (for example missing Subject Key Identifier). When secure
    verification fails for that reason, this function retries once without
    certificate verification unless OPEN_DATA_ALLOW_INSECURE_TLS forces it off.

    Args:
        url: Open data endpoint URL.

    Returns:
        Tuple of content-type and response text.
    """
    timeout = httpx.Timeout(30.0)
    verify_tls: bool = _should_verify_tls()

    async def _fetch(verify_ssl: bool) -> httpx.Response:
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            verify=verify_ssl,
        ) as client:
            return await client.get(url)

    try:
        response: httpx.Response = await _fetch(verify_tls)
        response.raise_for_status()
    except httpx.ConnectError as exc:
        if verify_tls and _is_tls_certificate_error(exc):
            LOGGER.warning(
                "Open data TLS verification failed for %s (%s); retrying without verification.",
                url,
                exc,
            )
            response = await _fetch(False)
            response.raise_for_status()
        else:
            raise

    return response.headers.get("content-type", "").lower(), response.text


def _parse_json_records(raw_payload: str) -> list[dict[str, Any]]:
    """Parse JSON open-data payload into normalized record list."""
    # Some government endpoints prepend UTF-8 BOM; strip it before parsing.
    sanitized_payload: str = raw_payload.lstrip("\ufeff")
    payload: Any = json.loads(sanitized_payload)
    if not isinstance(payload, dict):
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        return []
    infos: Any = payload.get("XML_Head", {}).get("Infos", {}).get("Info", [])
    if isinstance(infos, list):
        return [item for item in infos if isinstance(item, dict)]
    if isinstance(infos, dict):
        return [infos]
    return []


def _parse_csv_records(raw_payload: str) -> list[dict[str, Any]]:
    """Parse CSV payload into dictionary records.

    This parser is a standard fallback when a government endpoint serves CSV.
    """
    rows: list[dict[str, Any]] = []
    reader = csv.DictReader(raw_payload.splitlines())
    for row in reader:
        rows.append(dict(row))
    return rows


async def fetch_open_data(url: str) -> list[dict[str, Any]]:
    """Download and parse government open data from JSON/CSV endpoint."""
    content_type, raw_payload = await _download_open_data(url)
    parsed_path = urlparse(url).path.lower()
    if "csv" in content_type or parsed_path.endswith(".csv"):
        return _parse_csv_records(raw_payload)
    return _parse_json_records(raw_payload)


def build_poi_rows(
    records: list[dict[str, Any]],
    *,
    poi_type: PoiType,
    id_start: int = 1,
) -> list[tuple[Any, ...]]:
    """Convert open data records to PostgreSQL row tuples.

    Args:
        records: Raw open-data records.
        poi_type: Target POI type (EATS or ENTERTAINMENT).
        id_start: First integer id to assign.

    Returns:
        Normalized tuples ready for psycopg executemany.
    """
    rows: list[tuple[Any, ...]] = []
    poi_id: int = id_start
    assign_tags = (
        _assign_vibe_tags if poi_type == "EATS" else _assign_entertainment_vibe_tags
    )
    for record in records:
        name: str = str(record.get("Name") or "").strip()
        if not name:
            continue
        coords = parse_lat_lng(record.get("Py"), record.get("Px"))
        if coords is None:
            continue
        latitude, longitude = coords
        description: str = _record_description(record)
        vibe_tags_json: str = json.dumps(
            assign_tags(name=name, desc=description),
            ensure_ascii=False,
        )
        rows.append(
            (
                poi_id,
                name,
                poi_type,
                latitude,
                longitude,
                vibe_tags_json,
                description,
            )
        )
        poi_id += 1
    return rows


def bulk_insert_pois(rows: list[tuple[Any, ...]]) -> int:
    """Replace existing POIs and bulk insert new rows.

    Args:
        rows: Rows generated by build_poi_rows.

    Returns:
        Number of inserted rows.
    """
    if not rows:
        return 0
    with get_connection() as connection:
        connection.execute("DELETE FROM pois")
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO pois (
                    id,
                    name,
                    type,
                    latitude,
                    longitude,
                    vibe_tags,
                    description,
                    is_active
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
                """,
                rows,
            )
    return len(rows)


async def _fetch_source_records(
    poi_type: PoiType,
    url: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Fetch and summarize one open-data source.

    Args:
        poi_type: POI category label for reporting.
        url: Open-data endpoint URL.

    Returns:
        Tuple of parsed records and a source summary dict.

    Raises:
        Exception: When the remote endpoint cannot be reached or parsed.
    """
    records: list[dict[str, Any]] = await fetch_open_data(url=url)
    return records, {
        "poi_type": poi_type,
        "url": url,
        "remote_record_count": len(records),
        "reachable": True,
    }


async def _build_combined_rows(
    sources: dict[PoiType, str],
    *,
    allow_partial: bool,
) -> tuple[list[tuple[Any, ...]], dict[str, Any]]:
    """Fetch all configured sources and build combined POI rows.

    Args:
        sources: POI type to URL mapping.
        allow_partial: When True, continue if only some sources succeed.

    Returns:
        Combined insert rows and import metadata.

    Raises:
        RuntimeError: When no source succeeds and partial imports are disallowed.
    """
    combined_rows: list[tuple[Any, ...]] = []
    source_summaries: dict[str, dict[str, Any]] = {}
    would_insert_by_type: dict[str, int] = {}
    errors: list[str] = []
    next_id: int = 1

    for poi_type in ("EATS", "ENTERTAINMENT"):
        url: str = sources[poi_type]
        try:
            records, summary = await _fetch_source_records(poi_type, url)
            rows = build_poi_rows(records, poi_type=poi_type, id_start=next_id)
            next_id += len(rows)
            combined_rows.extend(rows)
            summary["would_insert"] = len(rows)
            source_summaries[poi_type.lower()] = summary
            would_insert_by_type[poi_type] = len(rows)
        except Exception as exc:
            message: str = f"{poi_type} import failed for {url}: {exc}"
            LOGGER.warning(message)
            errors.append(message)
            source_summaries[poi_type.lower()] = {
                "poi_type": poi_type,
                "url": url,
                "remote_record_count": 0,
                "would_insert": 0,
                "reachable": False,
                "error": str(exc),
            }
            would_insert_by_type[poi_type] = 0
            if not allow_partial:
                raise

    if not combined_rows and errors:
        raise RuntimeError("; ".join(errors))

    return combined_rows, {
        "sources": source_summaries,
        "would_insert_by_type": would_insert_by_type,
        "errors": errors,
    }


def dry_run_import(url: str | None = None) -> dict[str, Any]:
    """Run dry-run import preview synchronously."""
    return asyncio.run(dry_run_import_async(url=url))


async def dry_run_import_async(url: str | None = None) -> dict[str, Any]:
    """Preview an import without writing to PostgreSQL.

    Args:
        url: Optional legacy single URL (EATS only). When omitted, previews all sources.

    Returns:
        Summary with remote counts and current database size.
    """
    init_database()
    if url is not None:
        sources: dict[PoiType, str] = {
            "EATS": url,
            "ENTERTAINMENT": resolve_open_data_urls()["ENTERTAINMENT"],
        }
    else:
        sources = resolve_open_data_urls()

    combined_rows, meta = await _build_combined_rows(sources, allow_partial=True)
    current_count: int = count_active_pois()
    eats_summary: dict[str, Any] = meta["sources"].get("eats", {})
    entertainment_summary: dict[str, Any] = meta["sources"].get("entertainment", {})
    remote_total: int = int(eats_summary.get("remote_record_count", 0)) + int(
        entertainment_summary.get("remote_record_count", 0)
    )
    return {
        "remote_reachable": bool(combined_rows) or any(
            summary.get("reachable") for summary in meta["sources"].values()
        ),
        "remote_record_count": remote_total,
        "would_insert": len(combined_rows),
        "would_insert_by_type": meta["would_insert_by_type"],
        "current_poi_count": current_count,
        "url": sources["EATS"],
        "sources": meta["sources"],
        "errors": meta["errors"],
    }


async def run_import_once_async(
    *,
    triggered_by: str = "system",
    eats_url: str | None = None,
    entertainment_url: str | None = None,
) -> int:
    """Run one async import cycle and return inserted row count.

    Args:
        triggered_by: Actor label stored on import_runs.
        eats_url: Optional EATS URL override.
        entertainment_url: Optional ENTERTAINMENT URL override.

    Returns:
        Number of inserted rows in this cycle.

    Raises:
        Exception: When import fails and no rows can be written.
    """
    init_database()
    configured = resolve_open_data_urls()
    sources: dict[PoiType, str] = {
        "EATS": eats_url or configured["EATS"],
        "ENTERTAINMENT": entertainment_url or configured["ENTERTAINMENT"],
    }
    run_id: int = create_import_run(triggered_by=triggered_by)
    try:
        combined_rows, meta = await _build_combined_rows(sources, allow_partial=True)
        if not combined_rows:
            raise RuntimeError(
                meta["errors"][0]
                if meta["errors"]
                else "No POI rows produced from open-data sources."
            )
        inserted: int = bulk_insert_pois(combined_rows)
        if meta["errors"]:
            LOGGER.warning(
                "Open-data import completed with partial failures: %s",
                "; ".join(meta["errors"]),
            )
        finish_import_run(run_id, status="success", rows_imported=inserted)
        return inserted
    except Exception as exc:
        finish_import_run(
            run_id,
            status="failed",
            rows_imported=0,
            error_message=str(exc),
        )
        raise


def run_import_once(
    url: str | None = None,
    triggered_by: str = "system",
) -> int:
    """Run one import cycle and return inserted row count.

    Args:
        url: Optional legacy EATS-only URL override.
        triggered_by: Actor label stored on import_runs.

    Returns:
        Number of inserted rows in this cycle.
    """
    eats_url: str | None = url
    return asyncio.run(
        run_import_once_async(
            triggered_by=triggered_by,
            eats_url=eats_url,
        )
    )


def run_periodic_import(interval_minutes: int) -> None:
    """Continuously import open data with a fixed interval.

    Args:
        interval_minutes: Minutes between import cycles.
    """
    interval_seconds: int = max(interval_minutes, 1) * 60
    while True:
        inserted_count: int = run_import_once()
        print(
            f"Imported {inserted_count} rows into PostgreSQL from Taiwan open data."
        )
        print(f"Next sync in {max(interval_minutes, 1)} minute(s)...")
        time.sleep(interval_seconds)


def main() -> None:
    """Run open data import into PostgreSQL database."""
    logging.basicConfig(level=logging.INFO)
    load_env_file()
    interval_raw: str = os.getenv("OPEN_DATA_SYNC_INTERVAL_MINUTES", "").strip()
    if interval_raw:
        try:
            interval_minutes: int = int(interval_raw)
        except ValueError as exc:
            raise RuntimeError(
                "OPEN_DATA_SYNC_INTERVAL_MINUTES must be an integer."
            ) from exc
        run_periodic_import(interval_minutes=interval_minutes)
        return

    inserted_count: int = run_import_once()
    print(f"Imported {inserted_count} rows into PostgreSQL from Taiwan open data.")


if __name__ == "__main__":
    main()
