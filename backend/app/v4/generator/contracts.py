"""Rich multinational v4 contract, term, amendment, DoA, and multi-format DMS generator.

Populates all 23 contract.* tables, commercial schedules/indexation/FX-scaled rebates,
all 9 document.* tables (extraction runs, sections, facts, access policies, issues),
and generates authentic PDF/DOCX/JSON files with genuine new-byte DMS replacements.
"""

from __future__ import annotations

import hashlib
import json
import random
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from sqlalchemy import Connection, text

from app.v4.generator.doc_renderer import (
    MEDIA_TYPES,
    render_contract_docx,
    render_contract_pdf,
    render_json_payload,
)
from app.v4.generator.master_data import (
    BUYER_ENTITY_NAMES,
    CONTRACT_FAMILY_TITLES,
    doa_tier_for_amount_usd,
)

D = Decimal

# Grounded clauses keyed by contract family applicability (no cookie-cutter leakage!)
CLAUSE_LIBRARY: list[tuple[str, str, str, set[str], str]] = [
    (
        "CL-PRC-01",
        "pricing",
        "OBL-PRICE-CONFORMANCE",
        {"master_supply", "framework", "msa_sow", "maintenance", "logistics", "it_saas", "construction_capex"},
        "Prices stated in the Commercial Line Schedule are firm in {ccy} during each effective period [{eff_from}, {eff_to}). "
        "Any price modification requires a duly executed Amendment signed by authorized representatives per the Delegation of Authority matrix. "
        "Unsigned drafts or informal emails do not alter enforceable unit rates.",
    ),
    (
        "CL-PAY-01",
        "payment",
        "OBL-PAYMENT-TERMS",
        {"master_supply", "framework", "msa_sow", "maintenance", "logistics", "it_saas", "construction_capex"},
        "Undisputed invoices shall be settled in {ccy} within {net_days} days of receipt of a valid invoice matching accepted "
        "goods receipt or approved service entry. Retainage of {retainage}% applies to milestone deliverables where specified.",
    ),
    (
        "CL-DEL-01",
        "delivery",
        "OBL-DELIVERY-ON-TIME",
        {"master_supply", "framework", "logistics", "construction_capex"},
        "Supplier shall deliver covered Goods/shipments under {incoterm} (Incoterms 2020) to designated Buyer sites within "
        "a lead time of {lead_days} calendar days from Purchase Order release. Split shipments require advance ASN notice.",
    ),
    (
        "CL-QLT-01",
        "quality",
        "OBL-QUALITY-CERT-ACTIVE",
        {"master_supply", "framework", "construction_capex"},
        "Supplier manufacturing sites supplying covered Goods shall maintain valid IATF 16949 and ISO 9001 certifications "
        "throughout the contract term. Rejected or nonconforming Goods are subject to NCR, 8D CAPA, and RTV disposition.",
    ),
    (
        "CL-WAR-01",
        "warranty",
        "OBL-WARRANTY-REPLACEMENT",
        {"master_supply", "framework", "construction_capex"},
        "Supplier warrants all Goods against defects in materials and workmanship for {war_months} months from acceptance. "
        "Covered warranty replacements shall be provided free of charge; duplicate invoicing for covered replacements is prohibited.",
    ),
    (
        "CL-SVC-01",
        "service_level",
        "OBL-SLA-MAINTENANCE",
        {"maintenance", "msa_sow", "logistics", "it_saas"},
        "Service deliverables require completed task/checklist evidence and separate contractual acceptance by Buyer "
        "prior to invoicing. Technical completion alone does not constitute contractual acceptance. SLA credits apply to breaches.",
    ),
    (
        "CL-TRD-01",
        "trade",
        "OBL-TARIFF-PASSTHROUGH",
        {"master_supply", "framework", "logistics"},
        "Cross-border duties, tariffs, and customs surcharges may be passed through strictly to the extent supported by "
        "official tariff schedules (USITC/EU/HS), verified country-of-origin determinations, and customs entry documentation.",
    ),
    (
        "CL-FX-01",
        "fx",
        "OBL-FX-CONVERSION",
        {"master_supply", "framework", "msa_sow", "it_saas", "construction_capex"},
        "Where currency conversion applies, amounts shall be converted using {fx_provider} ({fx_rate_type}) published "
        "fixing rates with {rounding_mode} precision to {dec_places} decimal places.",
    ),
]


def _money(val: D, places: int = 2) -> D:
    q = D("1." + "0" * places) if places > 0 else D("1")
    return val.quantize(q, rounding=ROUND_HALF_UP)


def _det_uuid(seed: int, namespace: str) -> uuid.UUID:
    h = hashlib.sha256(f"{seed}:{namespace}".encode("utf-8")).digest()
    return uuid.UUID(bytes=h[:16], version=4)


def _weighted(rng: random.Random, weights: dict[str, float]) -> str:
    keys = list(weights.keys())
    return rng.choices(keys, weights=[float(weights[k]) for k in keys], k=1)[0]


def _dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def _select_clauses(fam: str, is_cross_border: bool) -> list[tuple[str, str, str, str]]:
    selected: list[tuple[str, str, str, str]] = []
    for cref, ctype, ob_key, fams, tmpl in CLAUSE_LIBRARY:
        if fam not in fams:
            continue
        if cref == "CL-TRD-01" and not is_cross_border:
            continue
        selected.append((cref, ctype, ob_key, tmpl))
    return selected


def generate_contracts_and_documents(
    conn: Connection,
    *,
    seed: int,
    tenant_id: uuid.UUID,
    cfg: dict[str, Any],
    h_start: date,
    h_end: date,
    docs_dir: Path,
    run_dir: Path,
    max_bytes: int,
    fx_vs_usd: dict[str, D],
    suppliers: list[dict[str, Any]],
    buyer_entities: list[dict[str, Any]],
    bu_ids: list[uuid.UUID],
    sites: list[dict[str, Any]],
    goods_items: list[dict[str, Any]],
    service_items: list[dict[str, Any]],
    programs: list[uuid.UUID],
    retention_policy_ids: dict[str, uuid.UUID],
    inc: Any,
    expected_outcomes: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Populate all 23 contract.* tables, 9 document.* tables, and commercial schedules/rebates.

    Returns (primary_bundles, all_bundles) so orchestrator drives all 7 contract families downstream.
    """
    rng = random.Random(int(hashlib.sha256(f"{seed}:contracts_v4_rich".encode()).hexdigest()[:16], 16))
    c_cfg = cfg["contracts_and_amendments"]
    c_min = int(c_cfg["min_contracts_per_supplier"])
    c_max = int(c_cfg["max_contracts_per_supplier"])
    l_min, l_max = c_cfg["lines_per_contract"]
    line_mix = c_cfg["line_type_mix"]
    price_mix = c_cfg["pricing_method_mix"]
    am_mix = c_cfg["amendment_status_mix"]
    incoterms = cfg["trade_and_tariffs"]["incoterms_enabled"]
    fx_provider = cfg["finance_fx_and_recovery"]["fx_providers"][0]
    fx_rate_type = cfg["finance_fx_and_recovery"]["fx_rate_types"][0]
    fx_rounding = cfg["finance_fx_and_recovery"]["fx_rounding_mode"]
    dec_places = int(cfg["finance_fx_and_recovery"]["rounding_decimal_places"])
    gen_docs = bool(cfg["source_systems_and_events"]["generate_documents"])
    max_docs = int(cfg["source_systems_and_events"]["max_generated_documents"])
    dms_replace_ratio = float(cfg["source_systems_and_events"].get("dms_document_replacement_ratio", 0.10))
    mid_month_ratio = float(c_cfg.get("mid_month_effective_amendment_ratio", 0.30))
    contract_ret_id = retention_policy_ids.get("contracts")

    docs_created = 0
    contract_counter = 0
    primary_bundles: list[dict[str, Any]] = []
    all_bundles: list[dict[str, Any]] = []

    # Ensure all 7 contract families appear across the portfolio
    all_families = ["master_supply", "framework", "msa_sow", "maintenance", "logistics", "it_saas", "construction_capex"]

    for s_idx, sup in enumerate(suppliers):
        n_contracts = rng.randint(c_min, c_max)
        supplier_contract_ids: list[uuid.UUID] = []

        for c_idx in range(n_contracts):
            contract_counter += 1
            con_id = _det_uuid(seed, f"con:{s_idx}:{c_idx}")
            supplier_contract_ids.append(con_id)
            con_num = f"CON-{contract_counter:06d}"
            specialty = sup.get("specialty", "direct")
            if s_idx == 0 and c_idx == 0:
                fam = "master_supply"
            elif s_idx == 1 and c_idx == 0:
                fam = "master_supply"
            elif specialty == "logistics":
                fam = "logistics" if c_idx == 0 else rng.choice(["logistics", "framework"])
            elif specialty == "maintenance":
                fam = "maintenance" if c_idx == 0 else rng.choice(["maintenance", "msa_sow"])
            elif c_idx == 0:
                fam = "master_supply"
            else:
                fam = rng.choices(
                    all_families,
                    weights=[0.20, 0.18, 0.18, 0.12, 0.10, 0.11, 0.11],
                    k=1,
                )[0]

            sle = sup["les"][c_idx % len(sup["les"])]
            ccy = sle["ccy"]
            fx_mult = fx_vs_usd.get(ccy, D("1.000000"))
            be = buyer_entities[(s_idx + c_idx) % len(buyer_entities)]
            is_cross_border = be["geo"]["code"] != sle["geo"]["code"]
            title = f"{CONTRACT_FAMILY_TITLES.get(fam, fam.replace('_', ' ').title())} — {sup['name']}"
            incoterm = rng.choice(incoterms) if fam in {"master_supply", "framework", "logistics", "construction_capex"} else "DAP"
            lead_days = rng.randint(7, 35)
            net_days = rng.choice(c_cfg["payment_terms_net_days_choices"])
            retainage_pct = D("10.00") if fam == "construction_capex" else (D("5.00") if rng.random() < c_cfg["retainage_contract_ratio"] else D("0.00"))
            war_months = rng.choice(cfg["quality_and_warranty"]["warranty_duration_months_choices"])
            srk = f"CLM-{h_start.year}-{contract_counter:05d}"

            # 1. contract.contracts (100% populated source_record_key!)
            conn.execute(
                text(
                    """
                    INSERT INTO contract.contracts
                    (id, tenant_id, contract_number, title, contract_family, governing_buyer_entity_id, primary_supplier_id, currency, status, source_system_key, source_record_key)
                    VALUES (:id, :tid, :cnum, :title, :fam, :be, :sup, :ccy, 'active', 'ApexERP', :srk)
                    """
                ),
                {"id": con_id, "tid": tenant_id, "cnum": con_num, "title": title, "fam": fam, "be": be["id"], "sup": sup["id"], "ccy": ccy, "srk": srk},
            )
            inc("contract.contracts")

            # 2. contract.contract_parties
            parties = [
                ("buyer_legal_entity", be["id"], "buyer"),
                ("supplier", sup["id"], "supplier_group"),
                ("supplier_legal_entity", sle["id"], "contracting_supplier"),
            ]
            if c_idx == 0 and s_idx % 4 == 0:
                parties.append(("guarantor", sup["id"], "parent_guarantor"))
            for pi, (ptype, pid, role) in enumerate(parties):
                conn.execute(
                    text(
                        "INSERT INTO contract.contract_parties (id, tenant_id, contract_id, party_type, party_id, role, valid_from) VALUES (:id, :tid, :cid, :pt, :pid, :role, :vf)"
                    ),
                    {"id": _det_uuid(seed, f"cp:{s_idx}:{c_idx}:{pi}"), "tid": tenant_id, "cid": con_id, "pt": ptype, "pid": pid, "role": role, "vf": h_start},
                )
                inc("contract.contract_parties")

            # 3. contract.contract_relationships
            if c_idx > 0 and supplier_contract_ids:
                rtype = "framework_calloff" if c_idx == 1 else "master_sow"
                conn.execute(
                    text(
                        "INSERT INTO contract.contract_relationships (id, tenant_id, from_contract_id, to_contract_id, relationship_type) VALUES (:id, :tid, :f, :t, :rt)"
                    ),
                    {"id": _det_uuid(seed, f"crel:{s_idx}:{c_idx}"), "tid": tenant_id, "f": supplier_contract_ids[0], "t": con_id, "rt": rtype},
                )
                inc("contract.contract_relationships")

            # Prepare lines & type-appropriate clauses BEFORE document rendering
            n_lines = rng.randint(l_min, l_max)
            lines_meta: list[dict[str, Any]] = []
            is_service_family = fam in {"maintenance", "logistics", "msa_sow", "it_saas", "construction_capex"}
            for li in range(n_lines):
                if c_idx == 0 and li == 0 and s_idx == 0:
                    ltype = "goods"
                elif is_service_family:
                    if fam == "it_saas":
                        ltype = "subscription" if li == 0 else "service"
                    elif fam == "construction_capex":
                        ltype = "milestone" if li == 0 else "service"
                    else:
                        ltype = "service" if li % 2 == 0 else "milestone"
                else:
                    ltype = "goods" if li < n_lines - 1 else rng.choice(["goods", "capacity"])
                pmethod = _weighted(rng, price_mix)
                if fam == "it_saas":
                    pmethod = "fixed"
                elif fam == "construction_capex":
                    pmethod = "milestone"
                g_item = goods_items[(contract_counter * 3 + li) % len(goods_items)] if ltype in {"goods", "hybrid_deliverable", "capacity"} else None
                if ltype in {"service", "hybrid_deliverable", "milestone", "subscription"}:
                    matching_svcs = [s for s in service_items if s.get("family") == fam]
                    pool = matching_svcs or service_items
                    sv_item = pool[(contract_counter + li) % len(pool)]
                else:
                    sv_item = None
                if g_item:
                    uom = g_item.get("uom", "EA")
                    desc = g_item.get("desc", f"Component assembly {li+1}")
                    lo = float(g_item.get("min_usd", 40.0))
                    hi = float(g_item.get("max_usd", 180.0))
                elif sv_item:
                    uom = sv_item.get("uom", "HR")
                    desc = sv_item.get("desc", f"Plant service {li+1}")
                    lo = float(sv_item.get("min_usd", 90.0))
                    hi = float(sv_item.get("max_usd", 220.0))
                else:
                    uom = "EA"
                    desc = f"Automotive Assembly — {con_num}"
                    lo, hi = 45.0, 180.0
                unit_price = _money(D(str(round(rng.uniform(lo, hi), 2))) * fx_mult, 4)
                lines_meta.append({
                    "line_no": li + 1,
                    "line_type": ltype,
                    "pricing_method": pmethod,
                    "goods_item_id": g_item["id"] if g_item else None,
                    "goods_hs_code": g_item.get("hs", "8708.99.8180") if g_item else None,
                    "service_item_id": sv_item["id"] if sv_item else None,
                    "description": desc,
                    "uom": uom,
                    "unit_price": unit_price,
                })

            covered_site_objs = [sites[(s_idx + c_idx + k) % len(sites)] for k in range(min(3, len(sites)))]
            covered_site_names = [f"{so['code']} ({so['geo']['code']})" for so in covered_site_objs]

            raw_clauses = _select_clauses(fam, is_cross_border)
            rendered_clauses = [
                (
                    cref,
                    ctype,
                    ob_key,
                    ctmpl.format(
                        ccy=ccy,
                        eff_from=h_start.isoformat(),
                        eff_to=h_end.isoformat(),
                        incoterm=incoterm,
                        lead_days=lead_days,
                        war_months=war_months,
                        net_days=net_days,
                        retainage=retainage_pct,
                        fx_provider=fx_provider,
                        fx_rate_type=fx_rate_type,
                        rounding_mode=fx_rounding,
                        dec_places=dec_places,
                    ),
                )
                for cref, ctype, ob_key, ctmpl in raw_clauses
            ]

            # Honest language metadata: bilingual header when non-EN entity, else 'en'
            doc_lang = sle["geo"]["lang"] if sle["geo"]["lang"] in {"de", "es", "ja", "hi"} else "en"
            buyer_legal_name = BUYER_ENTITY_NAMES.get(be["geo"]["code"], f"Apex Automotive {be['geo']['name']}")

            # 4. Render real contract document (alternating PDF & DOCX + JSON summary)
            doc_id = None
            use_pdf = (contract_counter % 2 == 0)
            if gen_docs and docs_created < max_docs and _dir_size(run_dir) < max_bytes:
                doc_id = _det_uuid(seed, f"doc:{con_num}:v1")
                ext = ".pdf" if use_pdf else ".docx"
                rel_name = f"{con_num}_v1{ext}"
                out_path = docs_dir / rel_name
                renderer = render_contract_pdf if use_pdf else render_contract_docx
                _, sha = renderer(
                    out_path,
                    con_num=con_num,
                    title=title,
                    fam=fam,
                    buyer_name=buyer_legal_name,
                    buyer_country=be["geo"]["code"],
                    supplier_name=sup["name"],
                    supplier_country=sle["geo"]["code"],
                    currency=ccy,
                    eff_from=h_start,
                    eff_to=h_end,
                    incoterm=incoterm,
                    net_days=net_days,
                    retainage_pct=retainage_pct,
                    covered_sites=covered_site_names,
                    lines_meta=lines_meta,
                    rendered_clauses=rendered_clauses,
                    language=doc_lang,
                    version_label="v1",
                )
                conn.execute(
                    text(
                        """
                        INSERT INTO document.document_assets
                        (id, tenant_id, logical_document_key, version_key, version_no, title, storage_ref, sha256, media_type, language, authority_status, issue_date, source_record_key)
                        VALUES (:id, :tid, :lkey, 'v1', 1, :title, :sref, :sha, :mt, :lang, 'authoritative', :idt, :srk)
                        """
                    ),
                    {
                        "id": doc_id,
                        "tid": tenant_id,
                        "lkey": f"DOC-{con_num}",
                        "title": f"{con_num} Executed Agreement",
                        "sref": f"v4/current_run/documents/{rel_name}",
                        "sha": sha,
                        "mt": MEDIA_TYPES[ext],
                        "lang": doc_lang,
                        "idt": h_start,
                        "srk": f"DMS-{con_num}-V1",
                    },
                )
                conn.execute(
                    text(
                        "INSERT INTO document.document_classifications (id, tenant_id, document_version_id, classification, language, sensitivity, confidence) VALUES (:id, :tid, :doc, :cls, :lang, 'confidential', 0.9900)"
                    ),
                    {"id": _det_uuid(seed, f"doccls:{con_num}"), "tid": tenant_id, "doc": doc_id, "cls": fam, "lang": doc_lang},
                )
                # Populate document_extraction_runs, document_sections, extracted_facts, document_access_policies
                run_id = _det_uuid(seed, f"docrun:{con_num}:v1")
                conn.execute(
                    text(
                        "INSERT INTO document.document_extraction_runs (id, tenant_id, document_version_id, run_no, parser_version, model_version, output_hash, created_at) VALUES (:id, :tid, :doc, 1, 'v4.0-layout', 'rules-2026.1', :oh, :ts)"
                    ),
                    {"id": run_id, "tid": tenant_id, "doc": doc_id, "oh": sha, "ts": datetime.combine(h_start, datetime.min.time(), timezone.utc) + timedelta(hours=6)},
                )
                for sec_idx, sec_name in enumerate(["1.Parties", "2.Sites", "3.PricingSchedule", "4.Clauses"]):
                    sh = hashlib.sha256(f"{con_num}:{sec_name}:{sha}".encode()).hexdigest()
                    conn.execute(
                        text(
                            "INSERT INTO document.document_sections (id, tenant_id, extraction_run_id, section_path, page_range, text_hash) VALUES (:id, :tid, :rid, :sp, :pg, :th)"
                        ),
                        {"id": _det_uuid(seed, f"docsec:{con_num}:{sec_idx}"), "tid": tenant_id, "rid": run_id, "sp": sec_name, "pg": f"p.{sec_idx+1}", "th": sh},
                    )
                    inc("document.document_sections")
                conn.execute(
                    text(
                        "INSERT INTO document.extracted_facts (id, tenant_id, extraction_run_id, fact_type, value, confidence, evidence_span, review_status) VALUES (:id, :tid, :rid, 'payment_terms', CAST(:val AS jsonb), 0.9850, :span, 'verified')"
                    ),
                    {
                        "id": _det_uuid(seed, f"docfact:{con_num}:pay"),
                        "tid": tenant_id,
                        "rid": run_id,
                        "val": json.dumps({"net_days": net_days, "currency": ccy, "retainage_pct": str(retainage_pct)}),
                        "span": f"Net {net_days} days in {ccy}",
                    },
                )
                conn.execute(
                    text(
                        "INSERT INTO document.document_access_policies (id, tenant_id, document_id, classification, access_scope, retention_policy_id) VALUES (:id, :tid, :doc, 'confidential', 'procurement_legal_only', :rp)"
                    ),
                    {"id": _det_uuid(seed, f"docpol:{con_num}"), "tid": tenant_id, "doc": doc_id, "rp": contract_ret_id},
                )
                inc("document.document_extraction_runs")
                inc("document.extracted_facts")
                inc("document.document_access_policies")
                if docs_created in {7, 23}:
                    conn.execute(
                        text(
                            "INSERT INTO document.document_processing_issues (id, tenant_id, document_version_id, issue_type, severity, status) VALUES (:id, :tid, :doc, 'low_ocr_confidence_signature_page', 'warning', 'open')"
                        ),
                        {"id": _det_uuid(seed, f"dociss:{con_num}"), "tid": tenant_id, "doc": doc_id},
                    )
                    inc("document.document_processing_issues")
                docs_created += 1
                inc("document.document_assets")
                inc("document.document_classifications")

                # Genuine DMS replacement v2 (new bytes + new SHA-256!)
                if docs_created < max_docs and rng.random() < dms_replace_ratio and _dir_size(run_dir) < max_bytes:
                    repl_id = _det_uuid(seed, f"doc:{con_num}:v2repl")
                    rel_repl = f"{con_num}_v2_clean{ext}"
                    _, repl_sha = renderer(
                        docs_dir / rel_repl,
                        con_num=con_num,
                        title=title,
                        fam=fam,
                        buyer_name=buyer_legal_name,
                        buyer_country=be["geo"]["code"],
                        supplier_name=sup["name"],
                        supplier_country=sle["geo"]["code"],
                        currency=ccy,
                        eff_from=h_start,
                        eff_to=h_end,
                        incoterm=incoterm,
                        net_days=net_days,
                        retainage_pct=retainage_pct,
                        covered_sites=covered_site_names,
                        lines_meta=lines_meta,
                        rendered_clauses=rendered_clauses,
                        language=doc_lang,
                        version_label="v2 (DMS Certified Copy)",
                        revision_banner="CERTIFIED REPLACEMENT SCAN — Supersedes v1 clerical header typo.",
                    )
                    conn.execute(
                        text(
                            """
                            INSERT INTO document.document_assets
                            (id, tenant_id, logical_document_key, version_key, version_no, title, storage_ref, sha256, media_type, language, authority_status, issue_date, source_record_key)
                            VALUES (:id, :tid, :lkey, 'v2-repl', 2, :title, :sref, :sha, :mt, :lang, 'authoritative', :idt, :srk)
                            """
                        ),
                        {
                            "id": repl_id,
                            "tid": tenant_id,
                            "lkey": f"DOC-{con_num}",
                            "title": f"{con_num} Certified Replacement Copy",
                            "sref": f"v4/current_run/documents/{rel_repl}",
                            "sha": repl_sha,
                            "mt": MEDIA_TYPES[ext],
                            "lang": doc_lang,
                            "idt": h_start + timedelta(days=14),
                            "srk": f"DMS-{con_num}-V2",
                        },
                    )
                    conn.execute(
                        text(
                            "INSERT INTO document.document_relations (id, tenant_id, from_document_id, to_document_id, relation_type, valid_from) VALUES (:id, :tid, :f, :t, 'supersedes', :vf)"
                        ),
                        {"id": _det_uuid(seed, f"docrel:repl:{con_num}"), "tid": tenant_id, "f": repl_id, "t": doc_id, "vf": h_start + timedelta(days=14)},
                    )
                    docs_created += 1
                    inc("document.document_assets")
                    inc("document.document_relations")

            # Also persist a JSON contract-feed snapshot for format diversity
            if c_idx == 0 and s_idx < 8 and docs_created < max_docs and gen_docs:
                jdoc_id = _det_uuid(seed, f"doc:{con_num}:json")
                jrel = f"{con_num}_feed.json"
                _, jsha = render_json_payload(
                    docs_dir / jrel,
                    {
                        "source_system": "ApexERP",
                        "contract_number": con_num,
                        "source_record_key": srk,
                        "contract_family": fam,
                        "buyer_entity": buyer_legal_name,
                        "supplier_name": sup["name"],
                        "currency": ccy,
                        "effective_from": h_start.isoformat(),
                        "effective_to": h_end.isoformat(),
                        "incoterm": incoterm,
                        "net_days": net_days,
                        "line_count": len(lines_meta),
                    },
                )
                conn.execute(
                    text(
                        """
                        INSERT INTO document.document_assets
                        (id, tenant_id, logical_document_key, version_key, version_no, title, storage_ref, sha256, media_type, language, authority_status, issue_date, source_record_key)
                        VALUES (:id, :tid, :lkey, 'v1', 1, :title, :sref, :sha, 'application/json', 'en', 'authoritative', :idt, :srk)
                        """
                    ),
                    {
                        "id": jdoc_id,
                        "tid": tenant_id,
                        "lkey": f"FEED-{con_num}",
                        "title": f"{con_num} CLM Metadata Feed (JSON)",
                        "sref": f"v4/current_run/documents/{jrel}",
                        "sha": jsha,
                        "idt": h_start,
                        "srk": f"DMS-FEED-{con_num}",
                    },
                )
                docs_created += 1
                inc("document.document_assets")

            # 5. contract.contract_versions
            cv_id = _det_uuid(seed, f"cv:{s_idx}:{c_idx}:1")
            exec_ts = datetime.combine(h_start, datetime.min.time(), timezone.utc)
            conn.execute(
                text(
                    "INSERT INTO contract.contract_versions (id, tenant_id, contract_id, version_no, document_version_id, signature_status, executed_at, valid_from, valid_to) VALUES (:id, :tid, :cid, 1, :doc, 'executed', :exec_at, :vf, :vt)"
                ),
                {"id": cv_id, "tid": tenant_id, "cid": con_id, "doc": doc_id, "exec_at": exec_ts, "vf": h_start, "vt": h_end},
            )
            inc("contract.contract_versions")

            # 6. extracted_clauses + contract_obligation_refs
            for ci_idx, (cref, ctype, ob_key, ctext) in enumerate(rendered_clauses):
                clause_id = None
                if doc_id is not None:
                    clause_id = _det_uuid(seed, f"clause:{con_num}:{cref}")
                    conn.execute(
                        text(
                            "INSERT INTO document.extracted_clauses (id, tenant_id, document_version_id, clause_ref, clause_type, text, page_range, review_status) VALUES (:id, :tid, :doc, :cref, :ct, :txt, :pg, 'verified')"
                        ),
                        {"id": clause_id, "tid": tenant_id, "doc": doc_id, "cref": cref, "ct": ctype, "txt": ctext, "pg": f"p.{2 + (ci_idx // 3)}"},
                    )
                    inc("document.extracted_clauses")
                conn.execute(
                    text(
                        "INSERT INTO contract.contract_obligation_refs (id, tenant_id, contract_version_id, clause_id, obligation_key, authority_status) VALUES (:id, :tid, :cv, :cid, :ob, 'authoritative')"
                    ),
                    {"id": _det_uuid(seed, f"obref:{con_num}:{cref}"), "tid": tenant_id, "cv": cv_id, "cid": clause_id, "ob": ob_key},
                )
                inc("contract.contract_obligation_refs")

            # 7. contract.contract_scopes
            for si_idx, so in enumerate(covered_site_objs):
                conn.execute(
                    text(
                        "INSERT INTO contract.contract_scopes (id, tenant_id, contract_version_id, scope_type, scope_id, inclusion_mode, valid_from) VALUES (:id, :tid, :cv, 'site', :sid, 'include', :vf)"
                    ),
                    {"id": _det_uuid(seed, f"cscope:{s_idx}:{c_idx}:site:{si_idx}"), "tid": tenant_id, "cv": cv_id, "sid": so["id"], "vf": h_start},
                )
                inc("contract.contract_scopes")
            if bu_ids:
                conn.execute(
                    text(
                        "INSERT INTO contract.contract_scopes (id, tenant_id, contract_version_id, scope_type, scope_id, inclusion_mode, valid_from) VALUES (:id, :tid, :cv, 'business_unit', :buid, 'include', :vf)"
                    ),
                    {"id": _det_uuid(seed, f"cscope:{s_idx}:{c_idx}:bu"), "tid": tenant_id, "cv": cv_id, "buid": bu_ids[s_idx % len(bu_ids)], "vf": h_start},
                )
                inc("contract.contract_scopes")

            # 8. Delivery, Payment, Renewal terms
            conn.execute(
                text(
                    "INSERT INTO contract.contract_delivery_terms (id, tenant_id, contract_version_id, incoterm, delivery_point, lead_time_days, valid_from) VALUES (:id, :tid, :cv, :inc, :dp, :ld, :vf)"
                ),
                {"id": _det_uuid(seed, f"cdt:{s_idx}:{c_idx}"), "tid": tenant_id, "cv": cv_id, "inc": incoterm, "dp": covered_site_objs[0]["code"], "ld": lead_days, "vf": h_start},
            )
            conn.execute(
                text(
                    "INSERT INTO contract.contract_payment_terms (id, tenant_id, contract_version_id, trigger_type, net_days, retainage_pct, early_pay_discount_pct) VALUES (:id, :tid, :cv, 'invoice_receipt', :net, :ret, :epd)"
                ),
                {"id": _det_uuid(seed, f"cpt:{s_idx}:{c_idx}"), "tid": tenant_id, "cv": cv_id, "net": net_days, "ret": retainage_pct, "epd": D("1.50") if net_days >= 45 else D("0.00")},
            )
            inc("contract.contract_delivery_terms")
            inc("contract.contract_payment_terms")

            if rng.random() < c_cfg["renewal_option_ratio"] or c_idx == 0:
                conn.execute(
                    text(
                        "INSERT INTO contract.contract_renewal_options (id, tenant_id, contract_version_id, option_type, notice_period_days, exercise_from, exercise_to) VALUES (:id, :tid, :cv, :ot, 90, :ef, :et)"
                    ),
                    {"id": _det_uuid(seed, f"cro:{s_idx}:{c_idx}"), "tid": tenant_id, "cv": cv_id, "ot": "auto_renew" if c_idx % 2 == 0 else "buyer_option", "ef": h_end - timedelta(days=120), "et": h_end - timedelta(days=30)},
                )
                inc("contract.contract_renewal_options")

            # 9. Decide amendment upfront so pricing intervals are cleanly split [h_start, eff) & [eff, h_end)
            n_amds = 2 if (s_idx in {0, 1} and c_idx == 0) else (1 if rng.random() < 0.45 else 0)
            executed_price_eff: date | None = None
            executed_new_price: D | None = None

            first_line_id = None
            first_unit_price = D("100.0000")
            first_line_type = "goods"
            first_goods_id = None
            first_pricing_id = None
            bundle_lines: list[dict[str, Any]] = []

            for lm in lines_meta:
                li = lm["line_no"] - 1
                cl_id = _det_uuid(seed, f"cl:{s_idx}:{c_idx}:{li}")
                conn.execute(
                    text(
                        "INSERT INTO contract.contract_lines (id, tenant_id, contract_version_id, line_no, line_type, goods_item_id, service_item_id, description, uom_code) VALUES (:id, :tid, :cv, :lno, :lt, :gid, :svid, :desc, :uom)"
                    ),
                    {"id": cl_id, "tid": tenant_id, "cv": cv_id, "lno": lm["line_no"], "lt": lm["line_type"], "gid": lm["goods_item_id"], "svid": lm["service_item_id"], "desc": lm["description"], "uom": lm["uom"]},
                )
                conn.execute(
                    text(
                        "INSERT INTO contract.contract_line_scopes (id, tenant_id, contract_line_id, scope_type, scope_id, valid_from) VALUES (:id, :tid, :cl, 'site', :sid, :vf)"
                    ),
                    {"id": _det_uuid(seed, f"cls:{s_idx}:{c_idx}:{li}"), "tid": tenant_id, "cl": cl_id, "sid": covered_site_objs[li % len(covered_site_objs)]["id"], "vf": h_start},
                )
                inc("contract.contract_lines")
                inc("contract.contract_line_scopes")

                pt_id = _det_uuid(seed, f"pt:{s_idx}:{c_idx}:{li}")
                conn.execute(
                    text(
                        "INSERT INTO contract.contract_pricing_terms (id, tenant_id, contract_line_id, pricing_method, currency, unit_amount, formula_ref, valid_from, valid_to) VALUES (:id, :tid, :cl, :pm, :ccy, :amt, :fref, :vf, :vt)"
                    ),
                    {"id": pt_id, "tid": tenant_id, "cl": cl_id, "pm": lm["pricing_method"], "ccy": ccy, "amt": lm["unit_price"], "fref": "STEEL_HRC_ADJ" if lm["pricing_method"] == "indexed" else None, "vf": h_start, "vt": h_end},
                )
                conn.execute(
                    text(
                        "INSERT INTO contract.contract_price_components (id, tenant_id, pricing_term_id, component_type, basis, rate) VALUES (:id, :tid, :pt, :ct, 'percent_of_unit', :rate)"
                    ),
                    {"id": _det_uuid(seed, f"cpc:{s_idx}:{c_idx}:{li}"), "tid": tenant_id, "pt": pt_id, "ct": "freight_surcharge" if lm["line_type"] == "goods" else "mobilization_fee", "rate": D("0.025000")},
                )
                inc("contract.contract_pricing_terms")
                inc("contract.contract_price_components")

                if lm["line_type"] in {"goods", "hybrid_deliverable", "capacity"}:
                    conn.execute(
                        text(
                            "INSERT INTO contract.contract_quality_terms (id, tenant_id, contract_line_id, quality_requirement, acceptance_rule, severity) VALUES (:id, :tid, :cl, 'IATF_16949 & zero critical defects', 'PPM <= 50', 'major')"
                        ),
                        {"id": _det_uuid(seed, f"cqt:{s_idx}:{c_idx}:{li}"), "tid": tenant_id, "cl": cl_id},
                    )
                    conn.execute(
                        text(
                            "INSERT INTO contract.contract_warranty_terms (id, tenant_id, contract_line_id, warranty_type, duration_months, trigger_event, remedy) VALUES (:id, :tid, :cl, 'manufacturing_defect', :dur, 'goods_acceptance', 'free_replacement_or_credit')"
                        ),
                        {"id": _det_uuid(seed, f"cwt:{s_idx}:{c_idx}:{li}"), "tid": tenant_id, "cl": cl_id, "dur": war_months},
                    )
                    inc("contract.contract_quality_terms")
                    inc("contract.contract_warranty_terms")
                if lm["line_type"] in {"service", "hybrid_deliverable", "milestone", "subscription"}:
                    conn.execute(
                        text(
                            "INSERT INTO contract.contract_service_terms (id, tenant_id, contract_line_id, service_metric, target_value, measurement_window) VALUES (:id, :tid, :cl, 'pm_on_time_completion', '98%', 'monthly')"
                        ),
                        {"id": _det_uuid(seed, f"cst:{s_idx}:{c_idx}:{li}"), "tid": tenant_id, "cl": cl_id},
                    )
                    inc("contract.contract_service_terms")

                conn.execute(
                    text(
                        "INSERT INTO commercial.commercial_schedules (id, tenant_id, contract_line_id, schedule_type, quantity_value, monetary_value, currency, period_from, period_to) VALUES (:id, :tid, :cl, 'volume_forecast', 1200.0000, :mv, :ccy, :pf, :pt)"
                    ),
                    {"id": _det_uuid(seed, f"csch:{s_idx}:{c_idx}:{li}"), "tid": tenant_id, "cl": cl_id, "mv": _money(D("1200") * lm["unit_price"]), "ccy": ccy, "pf": h_start, "pt": h_end},
                )
                inc("commercial.commercial_schedules")

                if lm["pricing_method"] == "indexed":
                    conn.execute(
                        text(
                            "INSERT INTO commercial.indexation_rules (id, tenant_id, pricing_term_id, index_key, formula, reset_frequency) VALUES (:id, :tid, :pt, 'STEEL_HRC', 'base * (idx_t / idx_0)', 'quarterly')"
                        ),
                        {"id": _det_uuid(seed, f"idxr:{s_idx}:{c_idx}:{li}"), "tid": tenant_id, "pt": pt_id},
                    )
                    inc("commercial.indexation_rules")

                bundle_lines.append({
                    "id": cl_id,
                    "pricing_id": pt_id,
                    "line_type": lm["line_type"],
                    "unit_price": lm["unit_price"],
                    "goods_item_id": lm["goods_item_id"],
                    "goods_hs_code": lm["goods_hs_code"],
                    "service_item_id": lm["service_item_id"],
                    "uom": lm["uom"],
                    "description": lm["description"],
                })
                if li == 0:
                    first_line_id = cl_id
                    first_unit_price = lm["unit_price"]
                    first_line_type = lm["line_type"]
                    first_goods_id = lm["goods_item_id"]
                    first_pricing_id = pt_id

            # FX-scaled commercial rebate programs ($250K–$1.5M USD eq. converted into contract currency!)
            if c_idx == 0 and rng.random() < max(0.35, float(c_cfg["rebate_program_ratio"])):
                usd_threshold = D(str(rng.choice([250000, 400000, 600000, 850000, 1200000, 1500000])))
                local_threshold = _money(usd_threshold * fx_mult, 2)
                conn.execute(
                    text(
                        "INSERT INTO commercial.rebate_programs (id, tenant_id, contract_id, rebate_type, threshold_amount, rate, currency, calculation_basis, period_from, period_to) VALUES (:id, :tid, :cid, 'annual_volume', :thr, :rate, :ccy, 'paid_spend', :pf, :pt)"
                    ),
                    {"id": _det_uuid(seed, f"reb:{s_idx}:{c_idx}"), "tid": tenant_id, "cid": con_id, "thr": local_threshold, "rate": D(str(rng.choice(["0.015000", "0.020000", "0.025000", "0.030000"]))), "ccy": ccy, "pf": h_start, "pt": h_end},
                )
                inc("commercial.rebate_programs")

            # 10. Contract executed event
            conn.execute(
                text(
                    "INSERT INTO contract.contract_events (id, tenant_id, contract_id, event_type, actor, occurred_at) VALUES (:id, :tid, :cid, 'CONTRACT_EXECUTED', 'legal_ops', :at)"
                ),
                {"id": _det_uuid(seed, f"cev:{s_idx}:{c_idx}"), "tid": tenant_id, "cid": con_id, "at": exec_ts},
            )
            inc("contract.contract_events")

            # 11. Amendments with real DoA tiers, closed/opened pricing intervals (X05), and AMENDMENT_EXECUTED events
            included_versions: list[dict[str, Any]] = [{"version_no": 1, "status": "executed"}]
            for ai in range(n_amds):
                am_no = f"AMD-{ai+1:03d}"
                if s_idx == 0 and c_idx == 0 and ai == 0:
                    am_status, am_eff, unauth = "executed", date(2026, 2, 15), False
                    impact_usd = D("650000")
                elif s_idx == 0 and c_idx == 0 and ai == 1:
                    am_status, am_eff, unauth = "draft_unsigned", date(2026, 4, 1), False
                    impact_usd = D("320000")
                elif s_idx == 1 and c_idx == 0 and ai == 0:
                    am_status, am_eff, unauth = "executed", date(2026, 3, 1), True
                    impact_usd = D("1400000")  # Executive-tier change signed by Plant Manager -> genuine DoA violation!
                elif s_idx == 1 and c_idx == 0 and ai == 1:
                    am_status, am_eff, unauth = "disputed", date(2026, 5, 1), False
                    impact_usd = D("420000")
                else:
                    am_status = _weighted(rng, am_mix)
                    day = 15 if (rng.random() < mid_month_ratio) else 1
                    month = 1 + rng.randint(1, 5)
                    am_eff = date(2026, month, day)
                    unauth = False
                    impact_usd = D(str(rng.choice([28000, 120000, 380000, 820000, 2400000])))

                doa_stage, doa_scope, doa_title = doa_tier_for_amount_usd(impact_usd)
                am_id = _det_uuid(seed, f"am:{s_idx}:{c_idx}:{ai}")
                am_doc_id = None
                if gen_docs and docs_created < max_docs and ai == 0 and _dir_size(run_dir) < max_bytes:
                    am_doc_id = _det_uuid(seed, f"doc:{con_num}:{am_no}")
                    ext = ".pdf" if use_pdf else ".docx"
                    rel_am = f"{con_num}_{am_no}{ext}"
                    renderer = render_contract_pdf if use_pdf else render_contract_docx
                    _, am_sha = renderer(
                        docs_dir / rel_am,
                        con_num=f"{con_num}/{am_no}",
                        title=f"Amendment {am_no} — {title}",
                        fam=fam,
                        buyer_name=buyer_legal_name,
                        buyer_country=be["geo"]["code"],
                        supplier_name=sup["name"],
                        supplier_country=sle["geo"]["code"],
                        currency=ccy,
                        eff_from=am_eff,
                        eff_to=h_end,
                        incoterm=incoterm,
                        net_days=net_days,
                        retainage_pct=retainage_pct,
                        covered_sites=covered_site_names,
                        lines_meta=lines_meta[:1],
                        rendered_clauses=rendered_clauses[:2],
                        language=doc_lang,
                        version_label=am_no,
                        signatory_title="Plant Purchasing Manager" if unauth else doa_title,
                        amendment_note=f"Amendment Status: {am_status.replace('_', ' ').title()} | Effective: {am_eff.isoformat()} | Annualized Impact: USD {impact_usd:,.2f}",
                    )
                    conn.execute(
                        text(
                            """
                            INSERT INTO document.document_assets
                            (id, tenant_id, logical_document_key, version_key, version_no, title, storage_ref, sha256, media_type, language, authority_status, issue_date, source_record_key)
                            VALUES (:id, :tid, :lkey, :vk, :vno, :title, :sref, :sha, :mt, :lang, :ast, :idt, :srk)
                            """
                        ),
                        {
                            "id": am_doc_id,
                            "tid": tenant_id,
                            "lkey": f"DOC-{con_num}",
                            "vk": am_no,
                            "vno": 2 + ai,
                            "title": f"{con_num} {am_no}",
                            "sref": f"v4/current_run/documents/{rel_am}",
                            "sha": am_sha,
                            "mt": MEDIA_TYPES[ext],
                            "lang": doc_lang,
                            "ast": "authoritative" if am_status == "executed" and not unauth else ("disputed" if am_status == "disputed" else "draft"),
                            "idt": am_eff,
                            "srk": f"DMS-{con_num}-{am_no}",
                        },
                    )
                    if doc_id is not None:
                        conn.execute(
                            text(
                                "INSERT INTO document.document_relations (id, tenant_id, from_document_id, to_document_id, relation_type, valid_from) VALUES (:id, :tid, :f, :t, 'amends', :vf)"
                            ),
                            {"id": _det_uuid(seed, f"docrel:{con_num}:{am_no}"), "tid": tenant_id, "f": am_doc_id, "t": doc_id, "vf": am_eff},
                        )
                        inc("document.document_relations")
                    docs_created += 1
                    inc("document.document_assets")

                am_exec_ts = datetime.combine(am_eff, datetime.min.time(), timezone.utc) if am_status == "executed" else None
                conn.execute(
                    text(
                        "INSERT INTO contract.contract_amendments (id, tenant_id, contract_id, amendment_number, amendment_type, status, proposed_effective_date, executed_at, document_version_id) VALUES (:id, :tid, :cid, :ano, 'price_change', :st, :eff, :ex, :doc)"
                    ),
                    {"id": am_id, "tid": tenant_id, "cid": con_id, "ano": am_no, "st": am_status, "eff": am_eff, "ex": am_exec_ts, "doc": am_doc_id},
                )
                conn.execute(
                    text(
                        "INSERT INTO contract.amendment_parties (id, tenant_id, amendment_id, party_id, role, signatory_name, signature_status, is_authorized_signatory) VALUES (:id, :tid, :am, :pid, 'buyer_signatory', :sn, :ss, :auth)"
                    ),
                    {"id": _det_uuid(seed, f"amp:{s_idx}:{c_idx}:{ai}"), "tid": tenant_id, "am": am_id, "pid": be["id"], "sn": "Plant Purchasing Manager" if unauth else doa_title, "ss": "signed" if am_status == "executed" else "pending", "auth": not unauth},
                )
                new_price = _money(first_unit_price * D("0.96"), 4)
                conn.execute(
                    text(
                        "INSERT INTO contract.amendment_changes (id, tenant_id, amendment_id, target_type, target_id, operation, before_value, after_value) VALUES (:id, :tid, :am, 'contract_pricing_term', :tid_pt, 'replace', CAST(:bv AS jsonb), CAST(:av AS jsonb))"
                    ),
                    {"id": _det_uuid(seed, f"amc:{s_idx}:{c_idx}:{ai}"), "tid": tenant_id, "am": am_id, "tid_pt": first_pricing_id, "bv": json.dumps({"unit_amount": str(first_unit_price)}), "av": json.dumps({"unit_amount": str(new_price)})},
                )
                conn.execute(
                    text(
                        "INSERT INTO contract.amendment_approvals (id, tenant_id, amendment_id, approval_stage, approver_scope, decision, decided_at) VALUES (:id, :tid, :am, :stg, :scp, :dec, :at)"
                    ),
                    {
                        "id": _det_uuid(seed, f"ama:{s_idx}:{c_idx}:{ai}"),
                        "tid": tenant_id,
                        "am": am_id,
                        "stg": doa_stage,
                        "scp": "plant_purchasing_manager" if unauth else doa_scope,
                        "dec": "approved" if am_status == "executed" and not unauth else ("rejected" if am_status == "rejected" else "pending"),
                        "at": am_exec_ts,
                    },
                )
                inc("contract.contract_amendments")
                inc("contract.amendment_parties")
                inc("contract.amendment_changes")
                inc("contract.amendment_approvals")
                included_versions.append({"amendment_number": am_no, "status": am_status, "authorized": not unauth})

                # Close prior pricing interval & insert new interval on FIRST executed amendment (X05!)
                if am_status == "executed" and not unauth and executed_price_eff is None and first_pricing_id is not None and am_eff > h_start:
                    conn.execute(
                        text("UPDATE contract.contract_pricing_terms SET valid_to = :eff WHERE id = :id"),
                        {"eff": am_eff, "id": first_pricing_id},
                    )
                    conn.execute(
                        text(
                            "INSERT INTO contract.contract_pricing_terms (id, tenant_id, contract_line_id, pricing_method, currency, unit_amount, valid_from, valid_to) VALUES (:id, :tid, :cl, :pm, :ccy, :amt, :vf, :vt)"
                        ),
                        {"id": _det_uuid(seed, f"pt:{s_idx}:{c_idx}:0:amd{ai}"), "tid": tenant_id, "cl": first_line_id, "pm": lines_meta[0]["pricing_method"], "ccy": ccy, "amt": new_price, "vf": am_eff, "vt": h_end},
                    )
                    inc("contract.contract_pricing_terms")
                    executed_price_eff = am_eff
                    executed_new_price = new_price

                if am_status == "executed":
                    conn.execute(
                        text(
                            "INSERT INTO contract.contract_events (id, tenant_id, contract_id, event_type, actor, occurred_at, source_ref) VALUES (:id, :tid, :cid, 'AMENDMENT_EXECUTED', :actor, :at, :sr)"
                        ),
                        {"id": _det_uuid(seed, f"cev:{s_idx}:{c_idx}:amd{ai}"), "tid": tenant_id, "cid": con_id, "actor": "plant_mgr" if unauth else doa_scope, "at": am_exec_ts, "sr": f"{con_num}/{am_no}"},
                    )
                    inc("contract.contract_events")

                if am_status == "disputed":
                    conn.execute(
                        text(
                            "INSERT INTO contract.contract_disputes (id, tenant_id, contract_id, amendment_id, dispute_type, status) VALUES (:id, :tid, :cid, :am, 'pricing_interpretation', 'open')"
                        ),
                        {"id": _det_uuid(seed, f"cdisp:{s_idx}:{c_idx}:{ai}"), "tid": tenant_id, "cid": con_id, "am": am_id},
                    )
                    inc("contract.contract_disputes")

                if s_idx == 0 and c_idx == 0 and ai == 0:
                    expected_outcomes["scenarios"]["C01"] = {
                        "contract_number": con_num,
                        "amendment_number": am_no,
                        "effective_date": am_eff.isoformat(),
                        "pre_amendment_price": str(first_unit_price),
                        "post_amendment_price": str(new_price),
                        "draft_amendment": "AMD-002",
                    }
                if s_idx == 1 and c_idx == 0 and ai == 0:
                    expected_outcomes["scenarios"]["A03"] = {
                        "contract_number": con_num,
                        "amendment_number": am_no,
                        "required_doa_stage": doa_stage,
                        "actual_signatory": "Plant Purchasing Manager",
                        "annualized_impact_usd": str(impact_usd),
                        "unauthorized_signatory": True,
                    }

            snap_hash = hashlib.sha256(json.dumps(included_versions, sort_keys=True).encode()).hexdigest()
            conn.execute(
                text(
                    "INSERT INTO contract.contract_obligations_snapshots (id, tenant_id, contract_id, as_of_date, resolution_hash, included_versions) VALUES (:id, :tid, :cid, :asof, :rh, CAST(:iv AS jsonb))"
                ),
                {"id": _det_uuid(seed, f"csnap:{s_idx}:{c_idx}"), "tid": tenant_id, "cid": con_id, "asof": date(2026, 6, 30), "rh": snap_hash, "iv": json.dumps(included_versions)},
            )
            inc("contract.contract_obligations_snapshots")

            bundle = {
                "s_idx": s_idx,
                "c_idx": c_idx,
                "contract_counter": contract_counter,
                "sup": sup,
                "sle": sle,
                "be": be,
                "con_id": con_id,
                "con_num": con_num,
                "fam": fam,
                "is_service_family": is_service_family,
                "ccy": ccy,
                "fx_mult": fx_mult,
                "net_days": net_days,
                "lead_days": lead_days,
                "covered_sites": covered_site_objs,
                "lines": bundle_lines,
                "first_line_id": first_line_id,
                "first_unit_price": executed_new_price or first_unit_price,
                "pre_amendment_price": first_unit_price,
                "amendment_eff_date": executed_price_eff,
                "first_line_type": first_line_type,
                "first_goods_id": first_goods_id,
                "first_uom": lines_meta[0]["uom"],
                "first_desc": lines_meta[0]["description"],
            }
            all_bundles.append(bundle)
            if c_idx == 0 and first_line_id is not None:
                primary_bundles.append(bundle)

    return primary_bundles, all_bundles
