"""Admin-only endpoints for Business Story Lifecycles and Manual Trigger Execution."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, ConfigDict

from app.lifecycles import (
    STORY_CATALOG,
    create_lifecycle,
    fire_manual_trigger,
    list_lifecycles,
    list_stories,
    resync_stories_from_packs,
)
from app.security import require_admin

router = APIRouter(
    prefix="/api/v1/admin/lifecycles",
    dependencies=[Depends(require_admin)],
    tags=["lifecycles"],
)


class CreateLifecycleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    story_id: str
    scope: str = ""


class FireTriggerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str = ""


@router.get("/catalog")
def get_story_catalog() -> dict[str, Any]:
    return {"stories": list(STORY_CATALOG.values())}


@router.get("/stories")
def get_stories(request: Request) -> dict[str, Any]:
    return {"stories": list_stories(request.app.state.settings.storage_root)}


@router.post("/sync")
def sync_from_packs(request: Request) -> dict[str, Any]:
    return resync_stories_from_packs(request.app.state.settings.storage_root)


@router.get("")
def get_lifecycles(
    request: Request,
    story_id: str | None = Query(default=None),
    story_type: str | None = Query(default=None),
    triggerable_only: bool = Query(default=False),
) -> dict[str, Any]:
    items = list_lifecycles(
        request.app.state.settings.storage_root,
        story_id=story_id,
        story_type=story_type,
        triggerable_only=triggerable_only,
    )
    return {"lifecycles": items}


@router.post("")
def api_create_lifecycle(payload: CreateLifecycleRequest, request: Request) -> dict[str, Any]:
    return create_lifecycle(
        request.app.state.settings.storage_root,
        story_id=payload.story_id,
        scope=payload.scope,
    )


@router.post("/{lifecycle_id}/triggers/{trigger_code}")
def api_fire_trigger(
    lifecycle_id: str,
    trigger_code: str,
    payload: FireTriggerRequest,
    request: Request,
) -> dict[str, Any]:
    return fire_manual_trigger(
        request.app.state.settings.storage_root,
        lifecycle_id=lifecycle_id,
        trigger_code=trigger_code,
        note=payload.note,
    )
