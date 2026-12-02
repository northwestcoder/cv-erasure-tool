"""Optional lightweight app-level access gate (complements Cloud Run IAM / IAP)."""

from __future__ import annotations

import hmac
import os
from fastapi import Header, HTTPException, Query, status


def get_configured_password() -> str:
    """Return the optional app access password from environment, if configured."""
    return os.getenv("APP_ACCESS_PASSWORD", "").strip()


async def verify_access(
    authorization: str | None = Header(default=None),
    x_app_token: str | None = Header(default=None),
    token: str | None = Query(default=None),
) -> None:
    """Verify bearer/header/query token when APP_ACCESS_PASSWORD is set."""
    expected = get_configured_password()
    if not expected:
        return

    provided = x_app_token or token
    if not provided and authorization and authorization.lower().startswith("bearer "):
        provided = authorization[7:].strip()

    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing application access token",
        )
