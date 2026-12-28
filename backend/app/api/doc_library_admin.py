"""Admin-only API serving the redesigned Document Library workspace (100% dynamic)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse

from app.doc_maker import load_libraries
from app.doc_maker.evidence import EVIDENCE_DEFAULT_LAYOUT
from app.doc_maker.renderer import find_soffice
from app.doc_maker.rules import PROFILE_LAYOUT_RULES
from app.errors import ApiError
from app.security import require_admin

router = APIRouter(
    prefix="/api/v1/admin/doc-library",
    dependencies=[Depends(require_admin)],
    tags=["doc-library"],
)


def _business_ready_template_ids() -> set[str]:
    ready: set[str] = set()
    for rules in PROFILE_LAYOUT_RULES.values():
        for r in rules:
            ready.add(r["template_id"])
    return ready


def _collect_generated_documents(storage_root: Path) -> list[dict[str, Any]]:
    dm_root = Path(storage_root) / "doc_maker"
    if not dm_root.is_dir():
        return []
    docs: list[dict[str, Any]] = []
    for child in sorted(dm_root.iterdir()):
        if not child.is_dir():
            continue
        if child.name == "evidence":
            for f in sorted(child.glob("*.docx")):
                pdf_exists = (child / f"{f.stem}.pdf").is_file()
                docs.append(
                    {
                        "doc_id": f.stem,
                        "pack_id": "EVIDENCE",
                        "pack_key": "evidence",
                        "supplier_name": "Various (Event Record)",
                        "profile_id": "EV",
                        "template_id": "—",
                        "title": f.stem,
                        "category": "enterprise_evidence",
                        "revision": "1.0",
                        "issued_on": "—",
                        "effective_from": "—",
                        "effective_to": None,
                        "approval_status": "Recorded",
                        "parent_doc_id": None,
                        "word_count": None,
                        "page_count": None,
                        "has_docx": True,
                        "has_pdf": pdf_exists,
                        "docx_url": f"/api/v1/admin/doc-maker/packs/evidence/documents/{f.stem}/docx",
                        "pdf_url": f"/api/v1/admin/doc-maker/packs/evidence/documents/{f.stem}/pdf" if pdf_exists else None,
                    }
                )
            continue

        prov_path = child / "_provenance_private.json"
        facts_path = child / "contract_facts.json"
        if not prov_path.is_file():
            continue
        prov = json.loads(prov_path.read_text(encoding="utf-8"))
        supplier_name = "—"
        if facts_path.is_file():
            facts = json.loads(facts_path.read_text(encoding="utf-8"))
            supplier_name = facts.get("supplier", {}).get("legal_name", "—")
        pack_id = prov.get("summary", {}).get("pack_id", child.name)
        for d in prov.get("documents", []):
            did = d["doc_id"]
            docx_exists = (child / f"{did}.docx").is_file()
            pdf_exists = (child / f"{did}.pdf").is_file()
            docs.append(
                {
                    "doc_id": did,
                    "pack_id": pack_id,
                    "pack_key": child.name,
                    "supplier_name": supplier_name,
                    "profile_id": d.get("profile_id"),
                    "template_id": d.get("template_id"),
                    "title": d.get("title"),
                    "category": d.get("category", "contract"),
                    "revision": d.get("revision", "1.0"),
                    "issued_on": d.get("issued_on"),
                    "effective_from": d.get("effective_from"),
                    "effective_to": d.get("effective_to"),
                    "approval_status": d.get("approval_status", "Approved"),
                    "parent_doc_id": d.get("parent_doc_id"),
                    "word_count": d.get("word_count"),
                    "page_count": d.get("page_count"),
                    "has_docx": docx_exists,
                    "has_pdf": pdf_exists,
                    "docx_url": f"/api/v1/admin/doc-maker/packs/{child.name}/documents/{did}/docx" if docx_exists else None,
                    "pdf_url": f"/api/v1/admin/doc-maker/packs/{child.name}/documents/{did}/pdf" if pdf_exists else None,
                }
            )
    return docs


@router.get("/overview")
def library_overview(request: Request) -> dict[str, Any]:
    libs = load_libraries(verify_sha256=False)
    ready_tids = _business_ready_template_ids()
    generated = _collect_generated_documents(request.app.state.settings.storage_root)

    contract_tpls = [m for m in libs.templates_by_id.values() if m["category"] == "contract"]
    ev_tpls = [m for m in libs.templates_by_id.values() if m["category"] == "enterprise_evidence"]

    maturity_counts: dict[str, int] = {}
    wording_total = 0
    for v in libs.variants_by_id.values():
        mat = v.get("maturity", "unknown")
        maturity_counts[mat] = maturity_counts.get(mat, 0) + 1
        wording_total += len(v.get("wording_variants", []))

    by_category: dict[str, int] = {}
    by_supplier: dict[str, int] = {}
    by_pack: dict[str, int] = {}
    for g in generated:
        by_category[g["category"]] = by_category.get(g["category"], 0) + 1
        by_supplier[g["supplier_name"]] = by_supplier.get(g["supplier_name"], 0) + 1
        by_pack[g["pack_id"]] = by_pack.get(g["pack_id"], 0) + 1

    return {
        "templates": {
            "total": len(libs.templates_by_id),
            "unique_profiles": len(libs.templates_by_profile),
            "contract_layouts": len(contract_tpls),
            "contract_profiles": len({m["profile_id"] for m in contract_tpls}),
            "evidence_layouts": len(ev_tpls),
            "evidence_profiles": len({m["profile_id"] for m in ev_tpls}),
            "doc_maker_ready_contract_profiles": len(PROFILE_LAYOUT_RULES),
            "doc_maker_ready_contract_layouts": len(ready_tids),
            "doc_maker_mapped_evidence_profiles": len(EVIDENCE_DEFAULT_LAYOUT),
        },
        "knowledge": {
            "obligation_families": len(libs.families_by_id),
            "semantic_variants": len(libs.variants_by_id),
            "wording_alternatives": wording_total,
            "maturity_breakdown": maturity_counts,
            "selection_constraints": len(libs.constraints_by_id),
            "evidence_mappings": len(libs.evidence_relationships),
            "template_profiles": len(libs.template_profiles_by_id),
        },
        "generated": {
            "total": len(generated),
            "pdfs_available": sum(1 for g in generated if g["has_pdf"]),
            "by_category": by_category,
            "by_supplier": by_supplier,
            "by_pack": by_pack,
        },
        "libreoffice_available": find_soffice() is not None,
    }


@router.get("/knowledge")
def library_knowledge(
    q: str = Query(default=""),
    domain: str = Query(default=""),
    maturity: str = Query(default=""),
) -> dict[str, Any]:
    libs = load_libraries(verify_sha256=False)
    ql = q.strip().lower()
    dl = domain.strip().lower()
    ml = maturity.strip().lower()

    families = []
    for f in libs.families_by_id.values():
        if dl and str(f.get("domain", "")).lower() != dl:
            continue
        blob = f"{f.get('rule_id')} {f.get('title')} {f.get('domain')} {f.get('original_clause_template', '')}".lower()
        if ql and ql not in blob:
            continue
        families.append(
            {
                "rule_id": f.get("rule_id"),
                "title": f.get("title"),
                "domain": f.get("domain"),
                "priority": f.get("priority"),
                "coverage_status": f.get("coverage_status"),
                "parameters": f.get("parameters", []),
                "evidence": f.get("evidence", []),
                "clause_summary": f.get("original_clause_template", ""),
                "variants": f.get("v02_semantic_variants", []),
            }
        )

    variants = []
    for v in libs.variants_by_id.values():
        if ml and str(v.get("maturity", "")).lower() != ml:
            continue
        blob = f"{v['variant_id']} {v['family_id']} {v['name']} {v.get('applicability', '')} {v.get('verification_model', '')}".lower()
        if ql and ql not in blob:
            continue
        variants.append(
            {
                "variant_id": v["variant_id"],
                "family_id": v["family_id"],
                "name": v["name"],
                "maturity": v["maturity"],
                "applicability": v.get("applicability", ""),
                "verification_model": v.get("verification_model", ""),
                "checks": v.get("checks", []),
                "evidence_forms": v.get("evidence_forms", []),
                "parameters": v.get("parameters", {}),
                "wording_variants": v.get("wording_variants", []),
                "verification_gates": v.get("verification_gates", ""),
            }
        )

    constraints = list(libs.constraints_by_id.values())
    if ql:
        constraints = [c for c in constraints if ql in f"{c['id']} {c['requirement']} {c['incompatibility_or_guard']}".lower()]

    profiles = [
        {
            "template_id": p.get("template_id"),
            "title": p.get("title"),
            "status": p.get("status"),
            "candidate_family_ids": p.get("candidate_family_ids", []),
            "refined_variant_ids": p.get("refined_variant_ids", []),
            "required_sections": p.get("required_sections", []),
            "selection_rule": p.get("selection_rule", ""),
        }
        for p in libs.template_profiles_by_id.values()
        if not ql or ql in f"{p.get('template_id')} {p.get('title')}".lower()
    ]

    domains = sorted({str(f.get("domain", "")) for f in libs.families_by_id.values() if f.get("domain")})
    return {
        "domains": domains,
        "families": families,
        "variants": variants,
        "constraints": constraints,
        "profiles": profiles,
    }


@router.get("/templates")
def library_templates(
    q: str = Query(default=""),
    category: str = Query(default=""),
    profile_id: str = Query(default=""),
    ready_only: bool = Query(default=False),
) -> dict[str, Any]:
    libs = load_libraries(verify_sha256=False)
    ready_contract_tids = _business_ready_template_ids()
    ql = q.strip().lower()
    items = []
    for m in sorted(libs.templates_by_id.values(), key=lambda x: x["template_id"]):
        if category and m["category"] != category:
            continue
        if profile_id and m["profile_id"] != profile_id:
            continue
        is_ready = (
            m["template_id"] in ready_contract_tids
            if m["category"] == "contract"
            else m["profile_id"] in EVIDENCE_DEFAULT_LAYOUT
        )
        if ready_only and not is_ready:
            continue
        blob = f"{m['template_id']} {m['profile_id']} {m['title']} {m.get('intended_context', '')}".lower()
        if ql and ql not in blob:
            continue
        items.append(
            {
                "template_id": m["template_id"],
                "profile_id": m["profile_id"],
                "variant_code": m.get("variant_code", ""),
                "variant_name": m.get("variant_name", ""),
                "category": m["category"],
                "title": m["title"],
                "intended_context": m.get("intended_context", ""),
                "theme": m.get("theme", ""),
                "required_fields": [f["data_key"] for f in m.get("fields", {}).values() if not f.get("optional")],
                "optional_fields": [f["data_key"] for f in m.get("fields", {}).values() if f.get("optional")],
                "sections": [{"data_key": s["data_key"], "heading": s["heading"], "optional": s["optional"]} for s in m.get("sections", [])],
                "tables": [
                    {
                        "data_key": t["data_key"],
                        "heading": t["heading"],
                        "optional": t["optional"],
                        "columns": [c["field"] for c in t.get("columns", [])],
                    }
                    for t in m.get("tables", [])
                ],
                "candidate_family_ids": m.get("candidate_family_ids", []),
                "refined_variant_ids": m.get("refined_variant_ids", []),
                "doc_maker_ready": is_ready,
                "support_status": (
                    "Business-Ready"
                    if (m["category"] == "contract" and is_ready)
                    else ("Mapped (Dynamic)" if is_ready else "Structural Only")
                ),
                "download_url": f"/api/v1/admin/doc-library/templates/{m['template_id']}/download",
            }
        )
    profiles = sorted({m["profile_id"] for m in libs.templates_by_id.values()})
    return {"profiles": profiles, "templates": items}


@router.get("/templates/{template_id}/download")
def download_source_template(template_id: str) -> FileResponse:
    libs = load_libraries(verify_sha256=False)
    meta = libs.templates_by_id.get(template_id)
    if meta is None:
        raise ApiError(404, "TEMPLATE_NOT_FOUND", f"Template '{template_id}' not found")
    path = (libs.template_root / meta["path"]).resolve()
    if libs.template_root not in path.parents or not path.is_file():
        raise ApiError(404, "TEMPLATE_FILE_MISSING", f"DOCX file missing for '{template_id}'")
    return FileResponse(
        path=path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=path.name,
    )


@router.get("/generated")
def library_generated(
    request: Request,
    q: str = Query(default=""),
    category: str = Query(default=""),
    supplier: str = Query(default=""),
    pack_id: str = Query(default=""),
) -> dict[str, Any]:
    all_docs = _collect_generated_documents(request.app.state.settings.storage_root)
    suppliers = sorted({d["supplier_name"] for d in all_docs})
    packs = sorted({d["pack_id"] for d in all_docs})
    ql = q.strip().lower()
    filtered = []
    for d in all_docs:
        if category and d["category"] != category:
            continue
        if supplier and d["supplier_name"] != supplier:
            continue
        if pack_id and d["pack_id"] != pack_id:
            continue
        blob = f"{d['doc_id']} {d['title']} {d['pack_id']} {d['supplier_name']} {d['profile_id']} {d['template_id']}".lower()
        if ql and ql not in blob:
            continue
        filtered.append(d)
    return {"suppliers": suppliers, "packs": packs, "documents": filtered}
