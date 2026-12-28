"""Admin-only HTTP API endpoints exposing the SCC Document Maker."""

from __future__ import annotations

import json
import re
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, Depends, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from app.doc_maker import (
    DocumentMakerError,
    generate_contract_pack,
    load_libraries,
    render_evidence,
)
from app.doc_maker.constraints import validate_contract_config
from app.doc_maker.evidence import EVIDENCE_DEFAULT_LAYOUT
from app.doc_maker.renderer import find_soffice
from app.doc_maker.rules import PROFILE_LAYOUT_RULES
from app.errors import ApiError
from app.security import require_admin

router = APIRouter(
    prefix="/api/v1/admin/doc-maker",
    dependencies=[Depends(require_admin)],
    tags=["doc-maker"],
)

CONFIGS_DIR = Path(__file__).resolve().parents[1] / "doc_maker" / "configs"
SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")


def _doc_maker_root(request: Request) -> Path:
    root = Path(request.app.state.settings.storage_root) / "doc_maker"
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def _safe_child(base: Path, name: str) -> Path:
    if not SAFE_NAME.match(name):
        raise ApiError(422, "INVALID_IDENTIFIER", f"Invalid identifier: {name!r}")
    candidate = (base / name).resolve()
    if base not in candidate.parents:
        raise ApiError(422, "INVALID_PATH", "Resolved path escapes storage root")
    return candidate


class GeneratePackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    config: dict[str, Any]
    seed: int = Field(default=42, ge=0, le=2_147_483_647)
    convert_pdf: bool = True


class RenderEvidenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str
    event_record: dict[str, Any]
    contract_context: dict[str, Any] | None = None
    template_id: str | None = None
    convert_pdf: bool = True


@router.get("/libraries")
def get_libraries_summary() -> dict[str, Any]:
    libs = load_libraries(verify_sha256=False)
    soffice = find_soffice()
    return {
        "templates_total": len(libs.templates_by_id),
        "profiles_total": len(libs.templates_by_profile),
        "contract_templates": sum(1 for m in libs.templates_by_id.values() if m["category"] == "contract"),
        "evidence_templates": sum(1 for m in libs.templates_by_id.values() if m["category"] == "enterprise_evidence"),
        "variants_total": len(libs.variants_by_id),
        "pilot_variants": sum(1 for v in libs.variants_by_id.values() if v["maturity"] == "pilot"),
        "constraints_total": len(libs.constraints_by_id),
        "business_ready_contract_profiles": sorted(PROFILE_LAYOUT_RULES.keys()),
        "mapped_evidence_profiles": sorted(EVIDENCE_DEFAULT_LAYOUT.keys()),
        "libreoffice_available": soffice is not None,
        "libreoffice_path": soffice,
        "issues": libs.validation_issues,
    }


@router.get("/configs")
def list_preset_configs() -> dict[str, Any]:
    presets: list[dict[str, Any]] = []
    for path in sorted(CONFIGS_DIR.glob("*.json")):
        if path.name == "evidence_samples.json":
            continue
        body = json.loads(path.read_text(encoding="utf-8"))
        presets.append(
            {
                "key": path.stem,
                "pack_id": body.get("pack_id", path.stem),
                "pack_type": body.get("pack_type", "UNKNOWN"),
                "supplier_name": body.get("supplier", {}).get("legal_name", ""),
                "document_count": len(body.get("documents", [])),
                "config": body,
            }
        )
    ev_path = CONFIGS_DIR / "evidence_samples.json"
    evidence_samples = json.loads(ev_path.read_text(encoding="utf-8")) if ev_path.is_file() else []
    return {"presets": presets, "evidence_samples": evidence_samples}


@router.post("/validate")
def validate_config(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
    libs = load_libraries(verify_sha256=False)
    try:
        warnings = validate_contract_config(body, libs)
        return {"valid": True, "errors": [], "warnings": warnings}
    except DocumentMakerError as exc:
        return {
            "valid": False,
            "errors": [{"code": exc.code, "message": exc.message, "details": exc.details}],
            "warnings": [],
        }


@router.post("/packs/generate")
def api_generate_pack(payload: GeneratePackRequest, request: Request) -> dict[str, Any]:
    root = _doc_maker_root(request)
    libs = load_libraries(verify_sha256=False)
    try:
        result = generate_contract_pack(
            config=payload.config,
            seed=payload.seed,
            out_dir=root,
            convert_pdf=payload.convert_pdf,
            libs=libs,
        )
    except DocumentMakerError as exc:
        raise ApiError(422, exc.code, exc.message, exc.details) from exc

    pack_key = Path(result.output_dir).name
    return {
        "pack_key": pack_key,
        "pack_id": result.pack_id,
        "pack_type": result.pack_type,
        "seed": result.seed,
        "buyer_id": result.buyer_id,
        "supplier_id": result.supplier_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "validation_summary": result.validation_summary,
        "documents": [
            {
                **asdict(d),
                "has_pdf": d.pdf_path is not None,
                "docx_url": f"/api/v1/admin/doc-maker/packs/{pack_key}/documents/{d.doc_id}/docx",
                "pdf_url": (
                    f"/api/v1/admin/doc-maker/packs/{pack_key}/documents/{d.doc_id}/pdf"
                    if d.pdf_path
                    else None
                ),
            }
            for d in result.documents
        ],
        "blocked_documents": result.blocked_documents,
        "facts_url": f"/api/v1/admin/doc-maker/packs/{pack_key}/facts",
    }


@router.get("/packs")
def list_generated_packs(request: Request) -> dict[str, Any]:
    root = _doc_maker_root(request)
    packs: list[dict[str, Any]] = []
    for child in sorted(root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not child.is_dir() or child.name == "evidence":
            continue
        prov_path = child / "_provenance_private.json"
        if not prov_path.is_file():
            continue
        prov = json.loads(prov_path.read_text(encoding="utf-8"))
        summary = prov.get("summary", {})
        docs_out = []
        for d in prov.get("documents", []):
            did = d["doc_id"]
            docx_exists = (child / f"{did}.docx").is_file()
            pdf_exists = (child / f"{did}.pdf").is_file()
            docs_out.append(
                {
                    **d,
                    "has_docx": docx_exists,
                    "has_pdf": pdf_exists,
                    "docx_url": f"/api/v1/admin/doc-maker/packs/{child.name}/documents/{did}/docx" if docx_exists else None,
                    "pdf_url": f"/api/v1/admin/doc-maker/packs/{child.name}/documents/{did}/pdf" if pdf_exists else None,
                }
            )
        packs.append(
            {
                "pack_key": child.name,
                "pack_id": summary.get("pack_id", child.name),
                "seed": summary.get("seed"),
                "updated_at": datetime.fromtimestamp(child.stat().st_mtime, tz=timezone.utc).isoformat(),
                "validation_summary": summary,
                "documents": docs_out,
                "blocked_documents": prov.get("blocked", []),
                "facts_url": f"/api/v1/admin/doc-maker/packs/{child.name}/facts",
            }
        )
    return {"packs": packs}


@router.get("/packs/{pack_key}/facts")
def get_pack_facts(pack_key: str, request: Request) -> dict[str, Any]:
    root = _doc_maker_root(request)
    pack_dir = _safe_child(root, pack_key)
    facts_path = pack_dir / "contract_facts.json"
    if not facts_path.is_file():
        raise ApiError(404, "FACTS_NOT_FOUND", f"No contract_facts.json found for pack '{pack_key}'")
    return json.loads(facts_path.read_text(encoding="utf-8"))


@router.get("/packs/{pack_key}/documents/{doc_id}/{fmt}")
def download_pack_document(pack_key: str, doc_id: str, fmt: str, request: Request) -> FileResponse:
    if fmt not in {"docx", "pdf"}:
        raise ApiError(422, "INVALID_FORMAT", "Format must be 'docx' or 'pdf'")
    root = _doc_maker_root(request)
    pack_dir = _safe_child(root, pack_key)
    file_path = _safe_child(pack_dir, f"{doc_id}.{fmt}")
    if not file_path.is_file():
        raise ApiError(404, "DOCUMENT_NOT_FOUND", f"Document '{doc_id}.{fmt}' not found in pack '{pack_key}'")
    media = (
        "application/pdf"
        if fmt == "pdf"
        else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    return FileResponse(
        path=file_path,
        media_type=media,
        filename=f"{doc_id}.{fmt}",
    )


@router.post("/evidence/render")
def api_render_evidence(payload: RenderEvidenceRequest, request: Request) -> dict[str, Any]:
    out_dir = _doc_maker_root(request) / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    libs = load_libraries(verify_sha256=False)
    try:
        res = render_evidence(
            document_profile=payload.profile_id,
            event_record=payload.event_record,
            contract_context=payload.contract_context,
            out_dir=out_dir,
            template_id=payload.template_id,
            convert_pdf=payload.convert_pdf,
            libs=libs,
        )
    except DocumentMakerError as exc:
        raise ApiError(422, exc.code, exc.message, exc.details) from exc
    return {
        **asdict(res),
        "docx_url": f"/api/v1/admin/doc-maker/packs/evidence/documents/{res.doc_id}/docx",
        "pdf_url": (
            f"/api/v1/admin/doc-maker/packs/evidence/documents/{res.doc_id}/pdf"
            if res.pdf_path
            else None
        ),
    }
