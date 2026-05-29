"""Admin API authentication dependencies."""

from __future__ import annotations

import os

from fastapi import Header, HTTPException


def verify_admin_key(x_admin_key: str | None = Header(default=None, alias="X-Admin-Key")) -> str:
    """Validate admin API key from request header.

    Args:
        x_admin_key: Value of X-Admin-Key header.

    Returns:
        Verified admin actor label.

    Raises:
        HTTPException: When key is missing or invalid.
    """
    expected: str = os.getenv("ADMIN_API_KEY", "").strip()
    if not expected:
        raise HTTPException(
            status_code=503,
            detail="ADMIN_API_KEY is not configured on the server.",
        )
    if not x_admin_key or x_admin_key != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing admin API key.")
    return "admin"
