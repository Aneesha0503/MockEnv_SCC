"""Bearer token authentication with strict source/admin role separation."""

from __future__ import annotations

import hmac
from typing import Literal

from fastapi import Depends, Request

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
    if hmac.compare_digest(token, settings.admin_api_key):
        return "admin"
    if hmac.compare_digest(token, settings.source_api_key):
        return "source"
    raise ApiError(401, "UNAUTHORIZED", "Invalid API token")


def require_source_or_admin_read(request: Request) -> Role:
    """Read-only source APIs accept SOURCE_API_KEY or explicit admin read token."""
    settings: Settings = request.app.state.settings
    token = _extract_bearer_token(request)
    return _identify_role(token, settings)


def require_admin(request: Request) -> Role:
    """Control/admin endpoints require ADMIN_API_KEY; SOURCE_API_KEY gets 403."""
    settings: Settings = request.app.state.settings
    token = _extract_bearer_token(request)
    role = _identify_role(token, settings)
    if role != "admin":
        raise ApiError(403, "FORBIDDEN", "Admin token required for this endpoint")
    return role
