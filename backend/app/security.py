"""Bearer token authentication enforcing distinct SOURCE_API_KEY (read-only) and ADMIN_API_KEY (admin/mutations).

Controlled by MOCK_AUTH_ENABLED (default: true). When disabled explicitly in local development,
requests are allowed without tokens for convenient UI browsing.
"""

from __future__ import annotations

import hmac
from typing import Literal

from fastapi import Request

from app.errors import ApiError
from app.settings import Settings

Role = Literal["source", "admin"]


def _extract_bearer_token(request: Request) -> str:
    auth = request.headers.get("Authorization")
    if not auth:
        raise ApiError(401, "UNAUTHORIZED", "Missing Authorization header")
    parts = auth.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise ApiError(401, "UNAUTHORIZED", "Authorization header must use Bearer token")
    return parts[1].strip()


def _identify_role(token: str, settings: Settings) -> Role:
    if settings.admin_api_key and hmac.compare_digest(token, settings.admin_api_key):
        return "admin"
    if settings.source_api_key and hmac.compare_digest(token, settings.source_api_key):
        return "source"
    raise ApiError(401, "UNAUTHORIZED", "Invalid API token")


def require_source_or_admin_read(request: Request) -> Role:
    """Enforce read-only SOURCE_API_KEY or ADMIN_API_KEY when MOCK_AUTH_ENABLED=true."""
    settings: Settings = request.app.state.settings
    if not settings.auth_enabled:
        auth = request.headers.get("Authorization")
        if not auth:
            return "source"
        return _identify_role(_extract_bearer_token(request), settings)
    token = _extract_bearer_token(request)
    return _identify_role(token, settings)


def require_admin(request: Request) -> Role:
    """Enforce ADMIN_API_KEY when MOCK_AUTH_ENABLED=true; reject SOURCE_API_KEY with 403."""
    settings: Settings = request.app.state.settings
    if not settings.auth_enabled:
        auth = request.headers.get("Authorization")
        if not auth:
            return "admin"
        role = _identify_role(_extract_bearer_token(request), settings)
        if role != "admin":
            raise ApiError(403, "FORBIDDEN", "Admin API token required for this endpoint")
        return role
    token = _extract_bearer_token(request)
    role = _identify_role(token, settings)
    if role != "admin":
        raise ApiError(403, "FORBIDDEN", "Source read-only token is not permitted on admin endpoints")
    return role
