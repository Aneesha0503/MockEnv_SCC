"""Public orchestrator for the SCC Document Maker."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from app.doc_maker.composer import compose_contract_document
from app.doc_maker.constraints import validate_contract_config
from app.doc_maker.evidence import render_evidence_document
from app.doc_maker.library_loader import load_libraries
from app.doc_maker.models import (
    DocumentMakerError,
    DocumentMetadata,
    EvidenceResult,
    LibraryIndex,
    PackResult,
)
from app.doc_maker.renderer import convert_docx_to_pdf, render_docx


def _resolve_libs(libs: LibraryIndex | None) -> LibraryIndex:
    return libs if libs is not None else load_libraries()


def _safe_filename(name: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in name)


def generate_document(
    document_profile: str,
    config: dict[str, Any],
    seed: int = 42,
    out_dir: str | Path = "./tmp/doc_maker_out",
    doc_id: str | None = None,
    convert_pdf: bool = True,
    libs: LibraryIndex | None = None,
) -> DocumentMetadata:
    """Generate a single contract document for the requested profile from business config."""
    lib_idx = _resolve_libs(libs)
    warnings = validate_contract_config(config, lib_idx)

    matches = [
        d for d in config["documents"]
        if d["profile_id"] == document_profile and (doc_id is None or d["doc_id"] == doc_id)
    ]
    if not matches:
        raise DocumentMakerError(
            "DOC_NOT_FOUND",
            f"No document matching profile '{document_profile}'" + (f" and doc_id '{doc_id}'" if doc_id else ""),
        )
    doc = matches[0]
    composed = compose_contract_document(doc, config, lib_idx, seed=seed)

    target_dir = Path(out_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    docx_path, docx_sha, word_count = render_docx(
        composed.template_id,
        composed.payload,
        target_dir / f"{_safe_filename(composed.doc_id)}.docx",
        lib_idx,
    )

    pdf_path: Path | None = None
    pdf_sha: str | None = None
    page_count: int | None = None
    doc_warnings = list(warnings) + list(composed.warnings)
    if convert_pdf:
        pdf_path, pdf_sha, page_count, warn = convert_docx_to_pdf(docx_path, target_dir)
        if warn:
            doc_warnings.append(warn)

    return DocumentMetadata(
        doc_id=composed.doc_id,
        profile_id=composed.profile_id,
        template_id=composed.template_id,
        title=composed.title,
        category=composed.category,
        revision=composed.revision,
        issued_on=composed.issued_on,
        effective_from=composed.effective_from,
        effective_to=composed.effective_to,
        parent_doc_id=composed.parent_doc_id,
        approval_status=composed.approval_status,
        route_reason=composed.route_reason,
        docx_path=str(docx_path),
        pdf_path=str(pdf_path) if pdf_path else None,
        docx_sha256=docx_sha,
        pdf_sha256=pdf_sha,
        page_count=page_count,
        word_count=word_count,
        referenced_records=composed.referenced_records,
        selected_clauses=composed.selected_clauses,
        selected_blocks=composed.selected_blocks,
        bound_parameters=composed.bound_parameters,
        warnings=doc_warnings,
    )


def generate_contract_pack(
    config: dict[str, Any],
    seed: int = 42,
    out_dir: str | Path = "./tmp/doc_maker_out",
    convert_pdf: bool = True,
    libs: LibraryIndex | None = None,
) -> PackResult:
    """Validate and generate all compatible documents in a contract pack.

    Saves private provenance JSON alongside generated DOCX/PDF files for testing/simulation;
    this private provenance must never be exposed to SCC as extracted knowledge.
    """
    lib_idx = _resolve_libs(libs)
    global_warnings = validate_contract_config(config, lib_idx)

    target_dir = Path(out_dir) / _safe_filename(config["pack_id"])
    target_dir.mkdir(parents=True, exist_ok=True)

    generated: list[DocumentMetadata] = []
    blocked: list[dict[str, Any]] = []

    for doc in config["documents"]:
        try:
            composed = compose_contract_document(doc, config, lib_idx, seed=seed)
            docx_path, docx_sha, word_count = render_docx(
                composed.template_id,
                composed.payload,
                target_dir / f"{_safe_filename(composed.doc_id)}.docx",
                lib_idx,
            )
            pdf_path: Path | None = None
            pdf_sha: str | None = None
            page_count: int | None = None
            doc_warnings = list(composed.warnings)
            if convert_pdf:
                pdf_path, pdf_sha, page_count, warn = convert_docx_to_pdf(docx_path, target_dir)
                if warn:
                    doc_warnings.append(warn)
            generated.append(
                DocumentMetadata(
                    doc_id=composed.doc_id,
                    profile_id=composed.profile_id,
                    template_id=composed.template_id,
                    title=composed.title,
                    category=composed.category,
                    revision=composed.revision,
                    issued_on=composed.issued_on,
                    effective_from=composed.effective_from,
                    effective_to=composed.effective_to,
                    parent_doc_id=composed.parent_doc_id,
                    approval_status=composed.approval_status,
                    route_reason=composed.route_reason,
                    docx_path=str(docx_path),
                    pdf_path=str(pdf_path) if pdf_path else None,
                    docx_sha256=docx_sha,
                    pdf_sha256=pdf_sha,
                    page_count=page_count,
                    word_count=word_count,
                    referenced_records=composed.referenced_records,
                    selected_clauses=composed.selected_clauses,
                    selected_blocks=composed.selected_blocks,
                    bound_parameters=composed.bound_parameters,
                    warnings=doc_warnings,
                )
            )
        except DocumentMakerError as exc:
            blocked.append(
                {
                    "doc_id": doc.get("doc_id"),
                    "profile_id": doc.get("profile_id"),
                    "code": exc.code,
                    "reason": exc.message,
                }
            )

    summary = {
        "pack_id": config["pack_id"],
        "seed": seed,
        "documents_requested": len(config["documents"]),
        "documents_generated": len(generated),
        "documents_blocked": len(blocked),
        "pdfs_converted": sum(1 for d in generated if d.pdf_path is not None),
        "global_warnings": global_warnings,
    }

    provenance_path = target_dir / "_provenance_private.json"
    provenance_data = {
        "notice": "Private mock generation provenance. Do NOT expose to SCC as extracted knowledge.",
        "summary": summary,
        "documents": [asdict(d) for d in generated],
        "blocked": blocked,
    }
    provenance_path.write_text(json.dumps(provenance_data, indent=2), encoding="utf-8")

    # Structured machine-readable contractual facts for downstream Phase 3 synthetic data generator
    contract_facts_path = target_dir / "contract_facts.json"
    contract_facts = {
        "schema_version": "1.0",
        "pack_id": config["pack_id"],
        "pack_type": config["pack_type"],
        "seed": seed,
        "currency": config["currency"],
        "timezone": config.get("timezone", "Asia/Kolkata"),
        "term": config["term"],
        "buyer": config["buyer"],
        "supplier": config["supplier"],
        "sites": config.get("sites", []),
        "products": config.get("products", []),
        "equipment_assets": config.get("equipment_assets", []),
        "schedules": config.get("schedules", {}),
        "documents": [
            {
                "doc_id": d.doc_id,
                "profile_id": d.profile_id,
                "template_id": d.template_id,
                "revision": d.revision,
                "parent_doc_id": d.parent_doc_id,
                "issued_on": d.issued_on,
                "effective_from": d.effective_from,
                "effective_to_exclusive": d.effective_to,
                "approval_status": d.approval_status,
                "route_reason": d.route_reason,
                "referenced_records": d.referenced_records,
                "docx_sha256": d.docx_sha256,
                "pdf_sha256": d.pdf_sha256,
                "page_count": d.page_count,
                "word_count": d.word_count,
                "clauses": [
                    {
                        "clause_instance_id": c.clause_instance_id,
                        "variant_id": c.variant_id,
                        "family_id": c.family_id,
                        "wording_id": c.wording_id,
                        "verification_model": c.verification_model,
                        "scope": c.scope,
                        "parameters": c.parameters,
                    }
                    for c in d.selected_clauses
                ],
            }
            for d in generated
        ],
    }
    contract_facts_path.write_text(json.dumps(contract_facts, indent=2), encoding="utf-8")

    return PackResult(
        pack_id=config["pack_id"],
        pack_type=config["pack_type"],
        seed=seed,
        buyer_id=config["buyer"]["party_id"],
        supplier_id=config["supplier"]["party_id"],
        output_dir=str(target_dir),
        documents=generated,
        blocked_documents=blocked,
        validation_summary=summary,
        provenance_path=str(provenance_path),
    )


def render_evidence(
    document_profile: str,
    event_record: dict[str, Any],
    contract_context: dict[str, Any] | None = None,
    out_dir: str | Path = "./tmp/doc_maker_out/evidence",
    template_id: str | None = None,
    convert_pdf: bool = True,
    libs: LibraryIndex | None = None,
) -> EvidenceResult:
    """Render an observed supporting evidence document (E01–E25) without modifying observed values."""
    lib_idx = _resolve_libs(libs)
    return render_evidence_document(
        document_profile=document_profile,
        event_record=event_record,
        libs=lib_idx,
        out_dir=Path(out_dir),
        contract_context=contract_context,
        template_id=template_id,
        convert_pdf=convert_pdf,
    )
