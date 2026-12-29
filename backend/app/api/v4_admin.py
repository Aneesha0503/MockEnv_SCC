"""Admin & read-only browse endpoints for the SCC v4 multinational schema and dataset generator."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import Engine, create_engine, text

from app.errors import ApiError
from app.security import require_admin
from app.v4.config import (
    DEFAULT_PRESET,
    V4ConfigError,
    config_hash,
    list_presets,
    load_preset,
    load_schema,
    validate_v4_config,
)
from app.v4.db_setup import SOURCE_SIDE_SCHEMAS, count_v4_tables
from app.v4.events import advance_v4_clock, execute_v4_event, list_v4_events
from app.v4.generator import generate_v4_dataset

router = APIRouter(
    prefix="/api/v1/v4",
    dependencies=[Depends(require_admin)],
    tags=["v4"],
)

_v4_engine_cache: Engine | None = None


def _get_v4_engine(request: Request) -> Engine:
    """Return a SQLAlchemy engine targeting V4_DB_URL (defaults to scc_v4_mock on same host)."""
    global _v4_engine_cache
    if _v4_engine_cache is not None:
        return _v4_engine_cache
    v4_url = os.environ.get("V4_DB_URL", "").strip()
    if not v4_url:
        base_url = request.app.state.settings.mock_db_url
        parts = urlsplit(base_url)
        v4_url = urlunsplit((parts.scheme, parts.netloc, "/scc_v4_mock", parts.query, parts.fragment))
    _v4_engine_cache = create_engine(v4_url, pool_pre_ping=True)
    return _v4_engine_cache


def _set_active_tenant_rls(conn) -> str | None:
    tid = conn.execute(text("SELECT id::text FROM platform.tenants ORDER BY created_at DESC LIMIT 1")).scalar()
    if tid:
        conn.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": tid})
    return tid


def _allowed_tables_in_schema(conn, schema: str) -> list[str]:
    if schema not in SOURCE_SIDE_SCHEMAS:
        raise ApiError(404, "NOT_FOUND", f"Unknown v4 source-side schema: {schema}")
    rows = conn.execute(
        text(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_type = 'BASE TABLE' AND table_schema = :sc
            ORDER BY table_name
            """
        ),
        {"sc": schema},
    ).all()
    return [r[0] for r in rows]


class GenerateRequest(BaseModel):
    preset: str = DEFAULT_PRESET
    config: dict[str, Any] | None = None


@router.get("/config/schema")
def get_v4_config_schema() -> dict[str, Any]:
    return load_schema()


@router.get("/config/presets")
def get_v4_config_presets() -> dict[str, Any]:
    return {"default": DEFAULT_PRESET, "presets": list_presets()}


@router.get("/config/presets/{preset_name}")
def get_v4_config_preset(preset_name: str) -> dict[str, Any]:
    try:
        cfg = load_preset(preset_name)
    except V4ConfigError as exc:
        raise ApiError(404, "NOT_FOUND", str(exc)) from exc
    return {"preset": preset_name, "config_hash": config_hash(cfg), "config": cfg}


@router.post("/config/validate")
def validate_v4_config_endpoint(body: dict[str, Any]) -> dict[str, Any]:
    try:
        validate_v4_config(body)
    except V4ConfigError as exc:
        raise ApiError(422, "VALIDATION_ERROR", str(exc)) from exc
    return {"valid": True, "config_hash": config_hash(body)}


@router.get("/schema/status")
def get_v4_schema_status(request: Request) -> dict[str, Any]:
    engine = _get_v4_engine(request)
    counts = count_v4_tables(engine)
    return {"schemas": counts, "total_tables": sum(counts.values())}


@router.get("/browse/domains")
def browse_v4_domains(request: Request) -> dict[str, Any]:
    """List all 13 v4 source-side schemas with table counts."""
    engine = _get_v4_engine(request)
    counts = count_v4_tables(engine)
    return {
        "domains": [{"schema": sc, "table_count": counts.get(sc, 0)} for sc in SOURCE_SIDE_SCHEMAS],
        "total_tables": sum(counts.values()),
    }


@router.get("/browse/{schema}")
def browse_v4_schema_tables(schema: str, request: Request) -> dict[str, Any]:
    """List all tables in a v4 schema along with live row counts under active tenant RLS."""
    engine = _get_v4_engine(request)
    with engine.begin() as conn:
        tables = _allowed_tables_in_schema(conn, schema)
        _set_active_tenant_rls(conn)
        result = []
        for t in tables:
            cnt = conn.execute(text(f'SELECT count(*)::int FROM "{schema}"."{t}"')).scalar() or 0
            result.append({"table": t, "row_count": cnt})
    return {"schema": schema, "tables": result}


@router.get("/browse/{schema}/{table}")
def browse_v4_table_rows(
    schema: str,
    table: str,
    request: Request,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    """Return paginated rows from any allowlisted v4 source-side table under active tenant RLS."""
    engine = _get_v4_engine(request)
    with engine.begin() as conn:
        tables = _allowed_tables_in_schema(conn, schema)
        if table not in tables:
            raise ApiError(404, "NOT_FOUND", f"Unknown table '{schema}.{table}'")
        tenant_id = _set_active_tenant_rls(conn)
        total = conn.execute(text(f'SELECT count(*)::int FROM "{schema}"."{table}"')).scalar() or 0
        rows_raw = conn.execute(
            text(f'SELECT * FROM "{schema}"."{table}" LIMIT :lim OFFSET :off'),
            {"lim": limit, "off": offset},
        ).mappings().all()
        rows = [
            {k: (str(v) if v is not None and not isinstance(v, (str, int, float, bool, list, dict)) else v) for k, v in r.items()}
            for r in rows_raw
        ]
    return {
        "schema": schema,
        "table": table,
        "tenant_id": tenant_id,
        "pagination": {"total": total, "limit": limit, "offset": offset},
        "data": rows,
    }


@router.get("/documents/{document_id}/download")
def download_v4_document(document_id: str, request: Request):
    """Safely serve a generated v4 document file with path traversal validation & SHA-256 header."""
    engine = _get_v4_engine(request)
    settings = request.app.state.settings
    with engine.begin() as conn:
        _set_active_tenant_rls(conn)
        row = conn.execute(
            text(
                "SELECT storage_ref, media_type, sha256, title FROM document.document_assets WHERE id = CAST(:id AS uuid)"
            ),
            {"id": document_id},
        ).mappings().first()
    if not row:
        raise ApiError(404, "NOT_FOUND", f"Document '{document_id}' not found")
    storage_root = Path(settings.storage_root).resolve()
    allowed_base = (storage_root / "v4" / "current_run" / "documents").resolve()
    target = (storage_root / str(row["storage_ref"])).resolve()
    if not str(target).startswith(str(allowed_base)):
        raise ApiError(403, "FORBIDDEN", "Invalid document storage path")
    if not target.is_file():
        raise ApiError(404, "NOT_FOUND", "Document file not present on disk")
    actual_sha = hashlib.sha256(target.read_bytes()).hexdigest()
    return FileResponse(
        path=str(target),
        media_type=row["media_type"],
        filename=target.name,
        headers={"X-Content-SHA256": actual_sha},
    )


@router.get("/contracts/{contract_id}/bundle")
def get_v4_contract_bundle(contract_id: str, request: Request) -> dict[str, Any]:
    """Return a contract header along with its versions, parties, scopes, lines, amendments, and disputes."""
    engine = _get_v4_engine(request)
    def _ser(rows):
        return [
            {k: (str(v) if v is not None and not isinstance(v, (str, int, float, bool, list, dict)) else v) for k, v in r.items()}
            for r in rows
        ]
    with engine.begin() as conn:
        _set_active_tenant_rls(conn)
        header = conn.execute(
            text("SELECT * FROM contract.contracts WHERE id = CAST(:id AS uuid)"),
            {"id": contract_id},
        ).mappings().first()
        if not header:
            raise ApiError(404, "NOT_FOUND", f"Contract '{contract_id}' not found")
        parties = conn.execute(text("SELECT * FROM contract.contract_parties WHERE contract_id = CAST(:id AS uuid)"), {"id": contract_id}).mappings().all()
        versions = conn.execute(text("SELECT * FROM contract.contract_versions WHERE contract_id = CAST(:id AS uuid) ORDER BY version_no"), {"id": contract_id}).mappings().all()
        amendments = conn.execute(text("SELECT * FROM contract.contract_amendments WHERE contract_id = CAST(:id AS uuid) ORDER BY amendment_number"), {"id": contract_id}).mappings().all()
        disputes = conn.execute(text("SELECT * FROM contract.contract_disputes WHERE contract_id = CAST(:id AS uuid)"), {"id": contract_id}).mappings().all()
        events = conn.execute(text("SELECT * FROM contract.contract_events WHERE contract_id = CAST(:id AS uuid) ORDER BY occurred_at"), {"id": contract_id}).mappings().all()
    return {
        "contract": _ser([header])[0],
        "parties": _ser(parties),
        "versions": _ser(versions),
        "amendments": _ser(amendments),
        "disputes": _ser(disputes),
        "events": _ser(events),
    }


@router.post("/generate")
def run_v4_generator(body: GenerateRequest, request: Request) -> dict[str, Any]:
    try:
        cfg = body.config if body.config is not None else load_preset(body.preset)
        validate_v4_config(cfg)
    except V4ConfigError as exc:
        raise ApiError(422, "VALIDATION_ERROR", str(exc)) from exc

    settings = request.app.state.settings
    engine = _get_v4_engine(request)
    return generate_v4_dataset(engine, cfg, settings.storage_root)


class ClockAdvanceRequest(BaseModel):
    to: str


class EventExecuteRequest(BaseModel):
    target_id: str | None = None
    idempotency_key: str | None = None
    params: dict[str, Any] | None = None


@router.get("/events")
def get_v4_events(request: Request) -> dict[str, Any]:
    return list_v4_events(_get_v4_engine(request))


@router.post("/events/{event_key}/execute")
def run_v4_event(
    event_key: str,
    request: Request,
    body: EventExecuteRequest | None = None,
) -> dict[str, Any]:
    settings = request.app.state.settings
    payload = body or EventExecuteRequest()
    try:
        return execute_v4_event(
            _get_v4_engine(request),
            event_key,
            target_id=payload.target_id,
            idempotency_key=payload.idempotency_key,
            params=payload.params,
            storage_root=settings.storage_root,
        )
    except ValueError as exc:
        raise ApiError(404, "NOT_FOUND", str(exc)) from exc


@router.post("/clock/advance")
def advance_clock_endpoint(body: ClockAdvanceRequest, request: Request) -> dict[str, Any]:
    try:
        return advance_v4_clock(_get_v4_engine(request), body.to)
    except ValueError as exc:
        raise ApiError(422, "VALIDATION_ERROR", f"Invalid ISO timestamp: {exc}") from exc
