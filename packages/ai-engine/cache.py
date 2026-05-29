"""Semantic caching utilities for recommendation responses.

This module implements a lightweight semantic cache manager with:
- text embedding via hashed token vectors
- cosine similarity matching
- geographic validation with Haversine distance
- optional JSONL persistence under packages/database
"""

from __future__ import annotations

import json
import math
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

EMBEDDING_DIMENSION: int = 256
EARTH_RADIUS_KM: float = 6371.0
MAX_GEO_DISTANCE_KM: float = 1.0


def _tokenize(text: str) -> list[str]:
    """Split text into lowercase tokens for embedding construction.

    Args:
        text: Input text that represents user vibe.

    Returns:
        List of non-empty lowercase alphanumeric tokens.
    """
    return [token for token in re.split(r"[^a-zA-Z0-9\u4e00-\u9fff]+", text.lower()) if token]


def _build_embedding(text: str, dimension: int = EMBEDDING_DIMENSION) -> list[float]:
    """Build a deterministic normalized embedding using hashed token counts.

    Args:
        text: Input text to encode.
        dimension: Vector dimension for hashed buckets.

    Returns:
        L2-normalized embedding vector.
    """
    vector: list[float] = [0.0] * dimension
    for token in _tokenize(text):
        index: int = hash(token) % dimension
        vector[index] += 1.0

    norm: float = math.sqrt(sum(value * value for value in vector))
    if norm == 0.0:
        return vector
    return [value / norm for value in vector]


def _cosine_similarity(vector_a: list[float], vector_b: list[float]) -> float:
    """Calculate cosine similarity between two vectors.

    Args:
        vector_a: First embedding vector.
        vector_b: Second embedding vector.

    Returns:
        Cosine similarity in [0.0, 1.0] for non-negative vectors.
    """
    if len(vector_a) != len(vector_b):
        return 0.0
    return sum(a * b for a, b in zip(vector_a, vector_b, strict=True))


def _haversine_distance_km(
    latitude_a: float,
    longitude_a: float,
    latitude_b: float,
    longitude_b: float,
) -> float:
    """Compute great-circle distance between two coordinates in kilometers.

    Args:
        latitude_a: Latitude of first point.
        longitude_a: Longitude of first point.
        latitude_b: Latitude of second point.
        longitude_b: Longitude of second point.

    Returns:
        Geographic distance in kilometers.
    """
    lat_a_rad: float = math.radians(latitude_a)
    lat_b_rad: float = math.radians(latitude_b)
    delta_lat: float = math.radians(latitude_b - latitude_a)
    delta_lng: float = math.radians(longitude_b - longitude_a)
    haversine: float = (
        math.sin(delta_lat / 2.0) ** 2
        + math.cos(lat_a_rad) * math.cos(lat_b_rad) * math.sin(delta_lng / 2.0) ** 2
    )
    return 2.0 * EARTH_RADIUS_KM * math.asin(math.sqrt(haversine))


@dataclass(slots=True)
class CacheRecord:
    """One semantic cache item."""

    user_vibe: str
    latitude: float
    longitude: float
    category: str
    ai_response: list[dict[str, Any]]
    embedding: list[float]

    def to_json_dict(self) -> dict[str, Any]:
        """Serialize cache record to JSON-compatible dictionary."""
        return {
            "user_vibe": self.user_vibe,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "category": self.category,
            "ai_response": self.ai_response,
            "embedding": self.embedding,
        }

    @classmethod
    def from_json_dict(cls, payload: dict[str, Any]) -> "CacheRecord":
        """Deserialize cache record from JSON dictionary."""
        return cls(
            user_vibe=str(payload["user_vibe"]),
            latitude=float(payload["latitude"]),
            longitude=float(payload["longitude"]),
            category=str(payload["category"]),
            ai_response=list(payload["ai_response"]),
            embedding=[float(value) for value in payload["embedding"]],
        )


class SemanticCacheManager:
    """Manage semantic recommendation cache with geo-aware validation."""

    def __init__(self, storage_path: Path | None = None) -> None:
        """Initialize cache manager and optionally load persisted records.

        Args:
            storage_path: JSONL file path for persistence. If None, in-memory only.
        """
        self._storage_path: Path | None = storage_path
        self._records: list[CacheRecord] = []
        self._lock: threading.Lock = threading.Lock()
        if self._storage_path is not None:
            self._storage_path.parent.mkdir(parents=True, exist_ok=True)
            self._load_from_disk()

    def _load_from_disk(self) -> None:
        """Load cache records from disk if the storage file exists."""
        if self._storage_path is None or not self._storage_path.exists():
            return
        for line in self._storage_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            payload: dict[str, Any] = json.loads(line)
            self._records.append(CacheRecord.from_json_dict(payload))

    def _append_to_disk(self, record: CacheRecord) -> None:
        """Persist one cache record as a JSONL line."""
        if self._storage_path is None:
            return
        with self._storage_path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record.to_json_dict(), ensure_ascii=False))
            file.write("\n")

    def get_cached_recommendation(
        self,
        user_vibe: str,
        latitude: float,
        longitude: float,
        category: str,
        threshold: float = 0.90,
    ) -> dict[str, Any] | None:
        """Get semantically and geographically matched recommendation cache.

        Args:
            user_vibe: Current user vibe text.
            latitude: Current user latitude.
            longitude: Current user longitude.
            category: Recommendation category.
            threshold: Minimum semantic similarity threshold.

        Returns:
            Cache hit payload with `recommendations` and `similarity`, or None.
        """
        query_embedding: list[float] = _build_embedding(user_vibe)
        best_record: CacheRecord | None = None
        best_similarity: float = 0.0

        with self._lock:
            records_snapshot: list[CacheRecord] = list(self._records)

        for record in records_snapshot:
            if record.category != category:
                continue

            similarity: float = _cosine_similarity(query_embedding, record.embedding)
            if similarity < threshold:
                continue

            distance_km: float = _haversine_distance_km(
                latitude_a=latitude,
                longitude_a=longitude,
                latitude_b=record.latitude,
                longitude_b=record.longitude,
            )
            if distance_km > MAX_GEO_DISTANCE_KM:
                continue

            if similarity > best_similarity:
                best_similarity = similarity
                best_record = record

        if best_record is None:
            return None
        return {
            "recommendations": best_record.ai_response,
            "similarity": best_similarity,
        }

    def list_records(self, limit: int = 100, offset: int = 0) -> list[dict[str, Any]]:
        """Return cache records for admin inspection.

        Args:
            limit: Maximum records to return.
            offset: Records to skip from the start.

        Returns:
            Serializable cache record dictionaries.
        """
        with self._lock:
            snapshot: list[CacheRecord] = list(self._records)
        page: list[CacheRecord] = snapshot[offset : offset + limit]
        return [
            {
                "index": offset + index,
                "user_vibe": record.user_vibe,
                "latitude": record.latitude,
                "longitude": record.longitude,
                "category": record.category,
                "recommendation_count": len(record.ai_response),
                "ai_response": record.ai_response,
            }
            for index, record in enumerate(page)
        ]

    def count_records(self) -> int:
        """Return total in-memory cache record count."""
        with self._lock:
            return len(self._records)

    def storage_stats(self) -> dict[str, Any]:
        """Return semantic cache storage diagnostics."""
        exists: bool = self._storage_path is not None and self._storage_path.exists()
        size_bytes: int = 0
        if exists and self._storage_path is not None:
            size_bytes = self._storage_path.stat().st_size
        return {
            "storage_path": str(self._storage_path) if self._storage_path else None,
            "file_exists": exists,
            "file_size_bytes": size_bytes,
            "record_count": self.count_records(),
        }

    def clear_all(self) -> int:
        """Remove all cache records from memory and truncate storage file.

        Returns:
            Number of records removed.
        """
        with self._lock:
            removed: int = len(self._records)
            self._records.clear()
            if self._storage_path is not None and self._storage_path.exists():
                self._storage_path.write_text("", encoding="utf-8")
            return removed

    def delete_matching(
        self,
        *,
        keyword: str | None = None,
        category: str | None = None,
    ) -> int:
        """Delete cache records matching optional filters.

        Returns:
            Number of records removed.
        """
        keyword_lower: str | None = keyword.lower() if keyword else None
        with self._lock:
            kept: list[CacheRecord] = []
            removed: int = 0
            for record in self._records:
                if category and record.category != category:
                    kept.append(record)
                    continue
                if keyword_lower and keyword_lower not in record.user_vibe.lower():
                    kept.append(record)
                    continue
                removed += 1
            self._records = kept
            if self._storage_path is not None:
                self._storage_path.write_text("", encoding="utf-8")
                for record in kept:
                    self._append_to_disk(record)
            return removed

    def list_entries(self, limit: int = 100) -> list[dict[str, Any]]:
        """Return cache entries for admin inspection.

        Args:
            limit: Maximum entries to return (most recent last in file order).

        Returns:
            Serializable cache entry dictionaries.
        """
        with self._lock:
            snapshot: list[CacheRecord] = list(self._records)
        entries: list[dict[str, Any]] = []
        for index, record in enumerate(snapshot[-limit:]):
            entries.append(
                {
                    "index": index,
                    "user_vibe": record.user_vibe,
                    "latitude": record.latitude,
                    "longitude": record.longitude,
                    "category": record.category,
                    "recommendation_count": len(record.ai_response),
                    "recommendations": record.ai_response,
                }
            )
        return entries

    def get_stats(self) -> dict[str, Any]:
        """Return semantic cache file and memory statistics."""
        file_exists: bool = (
            self._storage_path is not None and self._storage_path.exists()
        )
        file_size_bytes: int = (
            self._storage_path.stat().st_size
            if file_exists and self._storage_path is not None
            else 0
        )
        with self._lock:
            entry_count: int = len(self._records)
        return {
            "entry_count": entry_count,
            "file_exists": file_exists,
            "file_size_bytes": file_size_bytes,
            "storage_path": str(self._storage_path) if self._storage_path else None,
        }

    def clear_all(self) -> int:
        """Remove all in-memory cache entries and truncate persistence file.

        Returns:
            Number of entries removed.
        """
        with self._lock:
            removed: int = len(self._records)
            self._records.clear()
            if self._storage_path is not None and self._storage_path.exists():
                self._storage_path.write_text("", encoding="utf-8")
            return removed

    def delete_matching(
        self,
        *,
        keyword: str | None = None,
        category: str | None = None,
    ) -> int:
        """Delete cache entries matching optional filters.

        Args:
            keyword: Case-insensitive substring match on user_vibe.
            category: Exact category filter.

        Returns:
            Number of entries removed.
        """
        keyword_lower: str | None = keyword.lower() if keyword else None
        with self._lock:
            kept: list[CacheRecord] = []
            removed: int = 0
            for record in self._records:
                if category and record.category != category:
                    kept.append(record)
                    continue
                if keyword_lower and keyword_lower not in record.user_vibe.lower():
                    kept.append(record)
                    continue
                removed += 1
            self._records = kept
            if self._storage_path is not None:
                self._storage_path.write_text("", encoding="utf-8")
                for record in kept:
                    self._append_to_disk(record)
            return removed

    def set_cache(
        self,
        user_vibe: str,
        latitude: float,
        longitude: float,
        category: str,
        ai_response: list[dict[str, Any]],
    ) -> None:
        """Store one recommendation result into semantic cache.

        Args:
            user_vibe: Current user vibe text.
            latitude: Current user latitude.
            longitude: Current user longitude.
            category: Recommendation category.
            ai_response: Final AI recommendation results.
        """
        record: CacheRecord = CacheRecord(
            user_vibe=user_vibe,
            latitude=latitude,
            longitude=longitude,
            category=category,
            ai_response=ai_response,
            embedding=_build_embedding(user_vibe),
        )
        with self._lock:
            self._records.append(record)
            self._append_to_disk(record)


def build_default_cache_manager() -> SemanticCacheManager:
    """Build default cache manager with optional lightweight file storage."""
    storage_path: Path = Path(__file__).resolve().parents[1] / "database" / "semantic-cache.jsonl"
    return SemanticCacheManager(storage_path=storage_path)


cache_manager: SemanticCacheManager = build_default_cache_manager()
