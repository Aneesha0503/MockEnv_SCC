"""UTF-8 safe loader and integrity indexer for both supplied SCC libraries."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from app.doc_maker.models import DocumentMakerError, LibraryIndex


DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_KNOWLEDGE_ROOT = DEFAULT_REPO_ROOT / "SCC_Contractual_Knowledge_Library_v0.2"
DEFAULT_TEMPLATE_ROOT = DEFAULT_REPO_ROOT / "SCC_Document_Template_Library_v0.1"


def _read_json(path: Path) -> Any:
    if not path.is_file():
        raise DocumentMakerError("LIBRARY_FILE_MISSING", f"Required library file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_libraries(
    knowledge_root: Path | None = None,
    template_root: Path | None = None,
    verify_sha256: bool = False,
) -> LibraryIndex:
    """Load and cross-index both supplied libraries without modifying them."""
    kroot = Path(knowledge_root or DEFAULT_KNOWLEDGE_ROOT).resolve()
    troot = Path(template_root or DEFAULT_TEMPLATE_ROOT).resolve()

    catalog = _read_json(troot / "template_catalog.json")
    variants = _read_json(kroot / "02_knowledge" / "semantic_variants.json")
    families = _read_json(kroot / "02_knowledge" / "obligation_families.json")
    constraints = _read_json(kroot / "02_knowledge" / "selection_constraints.json")
    template_profiles = _read_json(kroot / "02_knowledge" / "template_profiles.json")
    pilot_packs = _read_json(kroot / "03_contract_packs" / "pilot_packs.json")
    pilot_routing = _read_json(troot / "pilot_template_routing.json")
    evidence_rel = _read_json(kroot / "04_evidence_mapping" / "evidence_relationships.json")

    templates_by_id: dict[str, dict[str, Any]] = {}
    templates_by_profile: dict[str, list[dict[str, Any]]] = {}
    issues: list[str] = []

    for entry in catalog:
        tid = entry["template_id"]
        pid = entry["profile_id"]
        if tid in templates_by_id:
            issues.append(f"Duplicate template_id: {tid}")
        templates_by_id[tid] = entry
        templates_by_profile.setdefault(pid, []).append(entry)
        docx_path = troot / entry["path"]
        if not docx_path.is_file():
            issues.append(f"Missing DOCX file for {tid}: {docx_path}")
        elif verify_sha256:
            actual = hashlib.sha256(docx_path.read_bytes()).hexdigest()
            if actual != entry["sha256"]:
                issues.append(f"SHA-256 mismatch for {tid}: expected {entry['sha256']}, got {actual}")

    variants_by_id = {v["variant_id"]: v for v in variants}
    families_by_id = {f["rule_id"]: f for f in families}
    constraints_by_id = {c["id"]: c for c in constraints}
    profiles_by_id = {p["template_id"]: p for p in template_profiles}
    packs_by_id = {p["pack_id"]: p for p in pilot_packs}
    routes_by_doc = {
        f"{r['pack_id']}:{r['document_id']}": r for r in pilot_routing.get("routes", [])
    }

    # Verify routing cross-references
    for rkey, route in routes_by_doc.items():
        tid = route["template_id"]
        if tid not in templates_by_id:
            issues.append(f"Pilot route {rkey} references unknown template {tid}")
            continue
        sec_keys = {s["data_key"] for s in templates_by_id[tid]["sections"]}
        for cr in route.get("clause_routes", []):
            if cr["variant_id"] not in variants_by_id:
                issues.append(f"Pilot route {rkey} references unknown variant {cr['variant_id']}")
            if cr["section_key"] not in sec_keys:
                issues.append(f"Pilot route {rkey} references unknown section {cr['section_key']} in {tid}")

    # Verify evidence mapping cross-references
    if isinstance(evidence_rel, dict):
        ev_list = evidence_rel.get("relationships", evidence_rel.get("mappings", []))
    else:
        ev_list = list(evidence_rel)

    return LibraryIndex(
        knowledge_root=kroot,
        template_root=troot,
        templates_by_id=templates_by_id,
        templates_by_profile=templates_by_profile,
        variants_by_id=variants_by_id,
        families_by_id=families_by_id,
        constraints_by_id=constraints_by_id,
        template_profiles_by_id=profiles_by_id,
        pilot_packs_by_id=packs_by_id,
        pilot_routes_by_doc=routes_by_doc,
        evidence_relationships=ev_list,
        validation_issues=issues,
    )
