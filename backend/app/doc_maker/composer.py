"""Document composer: merges bound fields, semantic clauses, content blocks, and dynamic tables."""

from __future__ import annotations

from typing import Any

from app.doc_maker.binding import bind_block_context, bind_clauses, bind_scalar_fields, bind_tables
from app.doc_maker.constraints import validate_no_forbidden_visible_terms
from app.doc_maker.content_blocks import render_content_block
from app.doc_maker.models import ComposedDocument, LibraryIndex
from app.doc_maker.rules import SECTION_CONTENT_BLOCKS, select_layout_for_document


def compose_contract_document(
    doc: dict[str, Any],
    config: dict[str, Any],
    libs: LibraryIndex,
    seed: int = 42,
) -> ComposedDocument:
    """Compose a complete, validated template payload for one contract document."""
    profile_id = doc["profile_id"]
    template_id, route_reason = select_layout_for_document(doc, config, libs, seed=seed)
    template_meta = libs.templates_by_id[template_id]

    fields = bind_scalar_fields(doc, config, template_meta)
    block_ctx = bind_block_context(doc, config)
    selected_clauses = bind_clauses(doc, template_meta, libs, seed=seed)
    tables, table_refs = bind_tables(profile_id, template_meta, doc, config)

    # Group bound semantic clauses by target template section
    clauses_by_sec: dict[str, list[str]] = {}
    for cl in selected_clauses:
        clauses_by_sec.setdefault(cl.section_key, []).append(cl.rendered_text)

    # Compose ordered sections: reusable prose blocks + exact bound knowledge clauses
    sections: dict[str, list[str]] = {}
    selected_blocks: list[str] = []
    for sec in template_meta["sections"]:
        skey = sec["data_key"]
        paras: list[str] = []
        for bid in SECTION_CONTENT_BLOCKS.get((profile_id, skey), []):
            paras.extend(render_content_block(bid, block_ctx, seed=seed, doc_id=doc["doc_id"]))
            selected_blocks.append(bid)
        paras.extend(clauses_by_sec.get(skey, []))
        if paras:
            sections[skey] = paras

    payload: dict[str, Any] = {
        "fields": fields,
        "sections": sections,
        "tables": tables,
    }

    # Hygiene gate: ensure zero internal/test labels appear in visible document content
    validate_no_forbidden_visible_terms(payload, doc["doc_id"])

    # Compute word count summary & provenance parameters
    bound_params = {
        "currency": config["currency"],
        "effective_from": doc["effective_from"],
        "effective_to_exclusive": doc.get("effective_to_exclusive"),
        "clauses": {
            cl.clause_instance_id: {
                "variant_id": cl.variant_id,
                "wording_id": cl.wording_id,
                "verification_model": cl.verification_model,
                "scope": cl.scope,
                "parameters": cl.parameters,
            }
            for cl in selected_clauses
        },
    }

    warnings: list[str] = []
    if route_reason.startswith("Fallback from"):
        warnings.append(route_reason)

    return ComposedDocument(
        doc_id=doc["doc_id"],
        profile_id=profile_id,
        template_id=template_id,
        title=template_meta["title"],
        category=template_meta["category"],
        revision=fields.get("document_version") or str(doc.get("revision", f"v{doc.get('version', 1)}.0")),
        issued_on=doc["issued_on"],
        effective_from=doc["effective_from"],
        effective_to=doc.get("effective_to_exclusive"),
        parent_doc_id=doc.get("parent_doc_id"),
        approval_status=str(doc.get("approval_status", "")),
        route_reason=route_reason,
        payload=payload,
        selected_clauses=selected_clauses,
        selected_blocks=selected_blocks,
        bound_parameters=bound_params,
        referenced_records=sorted(set(table_refs)),
        warnings=warnings,
    )
