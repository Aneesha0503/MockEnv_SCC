"""Admin and control-plane endpoints under /api/v1/admin/."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.events import (
    advance_clock,
    execute_single_event,
    list_events_payload,
    pause_run,
    resume_run,
)
from app.security import require_admin
from app.services import (
    create_config_version,
    get_config_payload,
    get_status_payload,
    initialize_environment,
    list_configs_payload,
    list_runs_payload,
    list_templates_payload,
    preview_template_pdf,
    reset_environment,
    save_template_version,
)
from app.validation import validate_config_body, verify_source_integrity

router = APIRouter(prefix="/api/v1/admin", dependencies=[Depends(require_admin)], tags=["admin"])


def _get_session(request: Request):
    factory = request.app.state.session_factory
    session: Session = factory()
    try:
        yield session
    finally:
        session.close()


class InitializeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_epoch: int = Field(ge=0)
    config_id: str | None = None
    through_stage: int = Field(default=1, ge=1, le=6)
    confirm_reset: bool = False


class ResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_epoch: int = Field(ge=0)
    confirmation: str


class TemplatePreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    template_key: str
    version: int = Field(default=1, ge=1)
    params: dict[str, Any]


@router.get("/status")
def admin_status(request: Request, session: Session = Depends(_get_session)) -> dict[str, Any]:
    return get_status_payload(session, request.app.state.settings)


@router.get("/config")
def admin_get_config(request: Request, session: Session = Depends(_get_session)) -> dict[str, Any]:
    return get_config_payload(session, request.app.state.settings)


@router.post("/config/validate")
def admin_validate_config(request: Request, body: Any = Body(...)) -> dict[str, Any]:
    return validate_config_body(body, request.app.state.settings.handoff_dir)


@router.post("/initialize")
def admin_initialize(
    payload: InitializeRequest,
    request: Request,
    session: Session = Depends(_get_session),
) -> dict[str, Any]:
    return initialize_environment(
        session=session,
        settings=request.app.state.settings,
        expected_epoch=payload.expected_epoch,
        config_id=payload.config_id,
        through_stage=payload.through_stage,
        confirm_reset=payload.confirm_reset,
    )


@router.post("/reset")
def admin_reset(
    payload: ResetRequest,
    request: Request,
    session: Session = Depends(_get_session),
) -> dict[str, Any]:
    return reset_environment(
        session=session,
        settings=request.app.state.settings,
        expected_epoch=payload.expected_epoch,
        confirmation=payload.confirmation,
    )


@router.get("/runs")
def admin_list_runs(session: Session = Depends(_get_session)) -> dict[str, Any]:
    return list_runs_payload(session)


@router.get("/templates")
def admin_list_templates(request: Request, session: Session = Depends(_get_session)) -> dict[str, Any]:
    return list_templates_payload(session, request.app.state.settings)


class ConfigSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: dict[str, Any]
    expected_revision: int = Field(ge=1)


class TemplateSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    base_version: int = Field(ge=1)
    content: str
    expected_revision: int = Field(ge=1)


@router.get("/configs")
def admin_list_configs(request: Request, session: Session = Depends(_get_session)) -> dict[str, Any]:
    return list_configs_payload(session, request.app.state.settings)


@router.post("/configs")
def admin_create_config(
    payload: ConfigSaveRequest,
    request: Request,
    session: Session = Depends(_get_session),
) -> dict[str, Any]:
    return create_config_version(
        session=session,
        settings=request.app.state.settings,
        body=payload.body,
        expected_revision=payload.expected_revision,
    )


@router.post("/templates")
def admin_save_template(
    payload: TemplateSaveRequest,
    request: Request,
    session: Session = Depends(_get_session),
) -> dict[str, Any]:
    return save_template_version(
        session=session,
        settings=request.app.state.settings,
        key=payload.key,
        base_version=payload.base_version,
        content=payload.content,
        expected_revision=payload.expected_revision,
    )


@router.post("/templates/preview")
def admin_preview_template(
    payload: TemplatePreviewRequest,
    request: Request,
    session: Session = Depends(_get_session),
) -> Response:
    pdf_bytes, filename = preview_template_pdf(
        settings=request.app.state.settings,
        template_key=payload.template_key,
        version=payload.version,
        params=payload.params,
        session=session,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
        },
    )


@router.get("/validation")
def admin_validation(request: Request, session: Session = Depends(_get_session)) -> dict[str, Any]:
    return verify_source_integrity(session, request.app.state.settings.storage_root)


class EpochRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_epoch: int = Field(ge=0)


class ClockAdvanceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_epoch: int = Field(ge=0)
    to: str


@router.get("/events")
def admin_list_events(
    status: str | None = Query(default=None),
    session: Session = Depends(_get_session),
) -> dict[str, Any]:
    return list_events_payload(session, status_filter=status)


@router.post("/events/{event_key}/execute")
def admin_execute_event(
    event_key: str,
    payload: EpochRequest,
    request: Request,
    session: Session = Depends(_get_session),
) -> dict[str, Any]:
    return execute_single_event(
        session=session,
        settings=request.app.state.settings,
        expected_epoch=payload.expected_epoch,
        event_key=event_key,
    )


@router.post("/clock/advance")
def admin_advance_clock(
    payload: ClockAdvanceRequest,
    request: Request,
    session: Session = Depends(_get_session),
) -> dict[str, Any]:
    return advance_clock(
        session=session,
        settings=request.app.state.settings,
        expected_epoch=payload.expected_epoch,
        target_iso=payload.to,
    )


@router.post("/pause")
def admin_pause(
    payload: EpochRequest,
    session: Session = Depends(_get_session),
) -> dict[str, Any]:
    return pause_run(session=session, expected_epoch=payload.expected_epoch)


@router.post("/resume")
def admin_resume(
    payload: EpochRequest,
    session: Session = Depends(_get_session),
) -> dict[str, Any]:
    return resume_run(session=session, expected_epoch=payload.expected_epoch)
