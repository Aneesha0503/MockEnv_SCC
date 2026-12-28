"""Supporting evidence document mapper (E01–E25).

Faithfully renders observed enterprise event records AS-IS without altering billed rates,
quantities, statuses, or flagging discrepancies. Compliance evaluation belongs solely to SCC.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.doc_maker.constraints import validate_no_forbidden_visible_terms
from app.doc_maker.models import DocumentMakerError, EvidenceResult, LibraryIndex
from app.doc_maker.renderer import convert_docx_to_pdf, render_docx

# Default preferred layout per evidence profile.
EVIDENCE_DEFAULT_LAYOUT: dict[str, str] = {
    "E01": "E01-A",
    "E02": "E02-A",
    "E03": "E03-A",
    "E04": "E04-A",
    "E05": "E05-A",
    "E06": "E06-A",
    "E07": "E07-A",
    "E08": "E08-A",
    "E09": "E09-A",
    "E10": "E10-A",
    "E11": "E11-B",
    "E12": "E12-A",
    "E13": "E13-A",
    "E14": "E14-A",
    "E15": "E15-A",
    "E16": "E16-A",
    "E17": "E17-A",
    "E18": "E18-A",
    "E19": "E19-A",
    "E20": "E20-A",
    "E21": "E21-A",
    "E22": "E22-A",
    "E23": "E23-A",
    "E24": "E24-A",
    "E25": "E25-A",
}


def render_evidence_document(
    document_profile: str,
    event_record: dict[str, Any],
    libs: LibraryIndex,
    out_dir: Path,
    contract_context: dict[str, Any] | None = None,
    template_id: str | None = None,
    convert_pdf: bool = True,
) -> EvidenceResult:
    """Map an observed event record directly into a compatible evidence DOCX/PDF template.

    Never alters observed billed amounts, quantities, or statuses to match the contract.
    """
    tid = template_id or EVIDENCE_DEFAULT_LAYOUT.get(document_profile)
    if not tid or tid not in libs.templates_by_id:
        raise DocumentMakerError(
            "EVIDENCE_UNKNOWN_PROFILE",
            f"Unsupported evidence profile '{document_profile}' or template '{template_id}'",
        )
    meta = libs.templates_by_id[tid]
    if meta["category"] != "enterprise_evidence":
        raise DocumentMakerError("EVIDENCE_NOT_EVIDENCE_TEMPLATE", f"Template '{tid}' is not an evidence template")

    raw_fields = dict(event_record.get("fields", {}))
    raw_sections = dict(event_record.get("sections", {}))
    raw_tables = dict(event_record.get("tables", {}))

    # Populate missing issuer/header context only if event omitted them (never overwrite observed values!)
    if contract_context:
        raw_fields.setdefault("issuer_name", contract_context.get("issuer_name", ""))
        raw_fields.setdefault("buyer_name", contract_context.get("buyer_name", ""))
        raw_fields.setdefault("supplier_name", contract_context.get("supplier_name", ""))
        raw_fields.setdefault("supplier_id", contract_context.get("supplier_id", ""))
        raw_fields.setdefault("contract_id", contract_context.get("contract_id", ""))

    # Project strictly to template-declared fields (checking required fields exist)
    fields: dict[str, str] = {}
    for fmeta in meta["fields"].values():
        key = fmeta["data_key"]
        val = raw_fields.get(key, "")
        if val in (None, "") and not fmeta["optional"]:
            raise DocumentMakerError(
                "EVIDENCE_MISSING_FIELD",
                f"Evidence '{document_profile}' ({tid}) missing required field '{key}'",
            )
        fields[key] = "" if val is None else str(val)

    # Project sections
    allowed_secs = {s["data_key"] for s in meta["sections"]}
    sections = {k: v for k, v in raw_sections.items() if k in allowed_secs and v}

    # Project tables strictly preserving observed row values
    tables: dict[str, list[dict[str, Any]]] = {}
    for tspec in meta["tables"]:
        tkey = tspec["data_key"]
        col_fields = [c["field"] for c in tspec["columns"]]
        rows = raw_tables.get(tkey, [])
        if not rows and not tspec["optional"]:
            raise DocumentMakerError(
                "EVIDENCE_MISSING_TABLE",
                f"Evidence '{document_profile}' ({tid}) requires non-empty table '{tkey}'",
            )
        if rows:
            tables[tkey] = [{f: ("" if r.get(f) is None else str(r.get(f))) for f in col_fields} for r in rows]

    payload = {"fields": fields, "sections": sections, "tables": tables}
    doc_id = str(
        event_record.get("doc_id")
        or raw_fields.get("invoice_id")
        or raw_fields.get("po_id")
        or raw_fields.get("grn_id")
        or raw_fields.get("inspection_id")
        or raw_fields.get("credit_memo_id")
        or raw_fields.get("claim_id")
        or raw_fields.get("work_order_id")
        or raw_fields.get("document_id")
        or f"{document_profile}-REC"
    )
    validate_no_forbidden_visible_terms(payload, doc_id)

    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in doc_id)
    docx_path, docx_sha, _ = render_docx(tid, payload, Path(out_dir) / f"{safe_name}.docx", libs)

    warnings: list[str] = []
    pdf_path: Path | None = None
    pdf_sha: str | None = None
    pages: int | None = None
    if convert_pdf:
        pdf_path, pdf_sha, pages, warn = convert_docx_to_pdf(docx_path, Path(out_dir))
        if warn:
            warnings.append(warn)

    return EvidenceResult(
        doc_id=doc_id,
        profile_id=document_profile,
        template_id=tid,
        event_record_id=str(event_record.get("event_record_id", doc_id)),
        docx_path=str(docx_path),
        pdf_path=str(pdf_path) if pdf_path else None,
        docx_sha256=docx_sha,
        pdf_sha256=pdf_sha,
        page_count=pages,
        warnings=warnings,
    )
