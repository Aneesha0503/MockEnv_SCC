"""Parameter and dynamic schedule binding engine (R11, R12, R15)."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from app.doc_maker.models import (
    DocumentMakerError,
    LibraryIndex,
    SelectedClause,
    format_date_display,
    format_money,
    parse_iso_date,
)
from app.doc_maker.rules import deterministic_pick_index, resolve_clause_section


def _inclusive_last_day(to_exclusive: str | None) -> str:
    if not to_exclusive:
        return ""
    d = parse_iso_date(to_exclusive)
    return format_date_display(d - timedelta(days=1))


def bind_scalar_fields(doc: dict[str, Any], config: dict[str, Any], template_meta: dict[str, Any]) -> dict[str, str]:
    """Bind standard header/party/date/signatory fields into the template's exact field keys."""
    buyer = config["buyer"]
    supplier = config["supplier"]
    issuer_name = config.get("issuer_name") or buyer["legal_name"]
    bsig = doc.get("buyer_signatory") or config.get("buyer_signatory") or {}
    ssig = doc.get("supplier_signatory") or config.get("supplier_signatory") or {}

    eff_from = format_date_display(doc["effective_from"])
    eff_to = _inclusive_last_day(doc.get("effective_to_exclusive"))

    common: dict[str, str] = {
        "issuer_name": issuer_name,
        "document_id": doc["doc_id"],
        "document_version": str(doc.get("revision", f"v{doc.get('version', 1)}.0")),
        "parent_contract_id": doc.get("parent_doc_id") or "",
        "issued_on": format_date_display(doc["issued_on"]),
        "effective_from": eff_from,
        "effective_to": eff_to,
        "buyer_name": buyer["legal_name"],
        "buyer_address": buyer.get("address", ""),
        "supplier_name": supplier["legal_name"],
        "supplier_address": supplier.get("address", ""),
        "for_the_buyer_name": bsig.get("name", ""),
        "for_the_buyer_designation": bsig.get("designation", ""),
        "for_the_buyer_date": format_date_display(bsig.get("decision_date") or doc["issued_on"]),
        "for_the_buyer_status": bsig.get("status", doc.get("approval_status", "")),
        "for_the_supplier_name": ssig.get("name", ""),
        "for_the_supplier_designation": ssig.get("designation", ""),
        "for_the_supplier_date": format_date_display(ssig.get("decision_date") or doc["issued_on"]),
        "for_the_supplier_status": ssig.get("status", doc.get("approval_status", "")),
    }

    fields: dict[str, str] = {}
    for fmeta in template_meta["fields"].values():
        key = fmeta["data_key"]
        val = common.get(key, "")
        if not val and not fmeta["optional"]:
            raise DocumentMakerError(
                "R11_MISSING_REQUIRED_FIELD",
                f"Template '{template_meta['template_id']}' requires field '{key}' for doc '{doc['doc_id']}'",
            )
        fields[key] = val
    return fields


def bind_block_context(doc: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    """Build named placeholder dictionary for reusable content blocks."""
    docs = config["documents"]
    by_profile = {d["profile_id"]: d["doc_id"] for d in docs}
    schedules = config.get("schedules", {})
    sites = config.get("sites", [])
    site_list = ", ".join(s.get("site_id", str(s)) if isinstance(s, dict) else str(s) for s in sites) or "designated buyer site"
    assets = config.get("equipment_assets", [])
    asset_list = ", ".join(a.get("asset_id", str(a)) if isinstance(a, dict) else str(a) for a in assets) or ", ".join(
        config.get("assets", [])
    ) or "covered equipment"

    rebate = schedules.get("rebate", {})
    sla = schedules.get("sla", {})
    warranty = schedules.get("warranty", {})
    price_rows = schedules.get("price_rows", [])
    price_basis = price_rows[0]["basis"] if price_rows else config.get("price_basis", "PO_ISSUE_DATE")

    rebate_ref = by_profile.get("C03")
    rebate_ref_clause = f"Volume Rebate Agreement ({rebate_ref})" if rebate_ref else "any executed commercial annex"

    return {
        "document_id": doc["doc_id"],
        "document_version": str(doc.get("revision", f"v{doc.get('version', 1)}.0")),
        "parent_contract_id": doc.get("parent_doc_id") or "the governing parent agreement",
        "buyer_name": config["buyer"]["legal_name"],
        "supplier_name": config["supplier"]["legal_name"],
        "site_list": site_list,
        "asset_list": asset_list,
        "currency": config["currency"],
        "issued_on_display": format_date_display(doc["issued_on"]),
        "effective_from_display": format_date_display(doc["effective_from"]),
        "effective_to_display": _inclusive_last_day(doc.get("effective_to_exclusive")) or "written termination",
        "price_schedule_ref": by_profile.get("C01", "the applicable Pricing Schedule"),
        "qaa_ref": by_profile.get("G06", "the applicable Quality Assurance Agreement"),
        "rebate_ref_clause": rebate_ref_clause,
        "warranty_ref": by_profile.get("C05", "the applicable Warranty Agreement"),
        "price_basis_display": price_basis.replace("_", " "),
        "applicability_event_display": str(doc.get("applicability_event", price_basis)).replace("_", " "),
        "rebate_period_display": (
            f"{format_date_display(rebate['period_from'])} to {_inclusive_last_day(rebate['period_to_exclusive'])}"
            if rebate
            else "the agreed period"
        ),
        "rebate_method": str(rebate.get("method", "RETROSPECTIVE")).title(),
        "billing_model": str(schedules.get("billing", {}).get("model", "TIME_AND_MATERIALS")).replace("_", " ").title(),
        "timezone": sla.get("timezone", config.get("timezone", "Asia/Kolkata")),
        "calendar_id": sla.get("calendar_id", "CAL-STD"),
        "operating_windows": sla.get("operating_windows", "Monday–Friday standard plant operating hours"),
        "warranty_start_event": str(warranty.get("start_event", "COMMISSIONING")).replace("_", " ").lower(),
        "covered_causes_text": "; ".join(warranty.get("covered_causes", ["verified manufacturing defects"])),
        "excluded_causes_text": "; ".join(
            warranty.get("excluded_causes", ["unauthorized modification", "misuse", "prescribed maintenance failure"])
        ),
    }


def bind_clauses(
    doc: dict[str, Any],
    template_meta: dict[str, Any],
    libs: LibraryIndex,
    seed: int,
) -> list[SelectedClause]:
    """Bind semantic clauses from the Knowledge Library with seed-controlled wording choice (R13, R14)."""
    bound: list[SelectedClause] = []
    for cl in doc.get("clauses", []):
        vid = cl["variant_id"]
        vmeta = libs.variants_by_id[vid]
        w_options = vmeta["wording_variants"]
        if cl.get("wording_id"):
            w = next((x for x in w_options if x["id"] == cl["wording_id"]), None)
            if w is None:
                raise DocumentMakerError("R13_UNKNOWN_WORDING", f"Unknown wording_id '{cl['wording_id']}' for '{vid}'")
        else:
            w = w_options[deterministic_pick_index(seed, f"wording:{doc['doc_id']}:{vid}:{cl.get('scope','')}", len(w_options))]

        params = dict(cl.get("parameters", {}))
        text = w["text"]
        for k, v in params.items():
            # Pretty-format numeric money strings without altering semantic parameter dict
            display_v = str(v)
            text = text.replace("{{" + k + "}}", display_v)
        if "{{" in text or "}}" in text:
            raise DocumentMakerError(
                "R11_UNRESOLVED_CLAUSE_PARAM",
                f"Clause variant '{vid}' in '{doc['doc_id']}' has unresolved marker in text: {text}",
            )
        sec_key = resolve_clause_section(doc["profile_id"], vid, template_meta, cl.get("section_key"))
        bound.append(
            SelectedClause(
                clause_instance_id=cl.get("clause_instance_id", f"{doc['doc_id']}-{vid}"),
                variant_id=vid,
                family_id=vmeta["family_id"],
                wording_id=w["id"],
                verification_model=vmeta["verification_model"],
                scope=str(cl.get("scope", "")),
                section_key=sec_key,
                parameters=params,
                rendered_text=text,
            )
        )
    return bound


def _rows_for_table(
    profile_id: str,
    table_spec: dict[str, Any],
    doc: dict[str, Any],
    config: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Build exact column-matched schedule rows for a template table (R12).

    Returns (rows, referenced_record_ids).
    """
    tkey = table_spec["data_key"]
    col_fields = [c["field"] for c in table_spec["columns"]]
    schedules = config.get("schedules", {})
    products = config.get("products", [])
    refs: list[str] = []
    docs_by_profile = {d["profile_id"]: d["doc_id"] for d in config["documents"]}

    def _project(raw: dict[str, Any]) -> dict[str, Any]:
        return {f: raw.get(f, "") for f in col_fields}

    # G01 Master Supply Agreement
    if profile_id == "G01" and tkey == "schedule":
        rows = []
        for p in products:
            refs.append(p["product_id"])
            rows.append(
                _project(
                    {
                        "product_id": p["product_id"],
                        "description": p.get("description", ""),
                        "uom": p["uom"],
                        "site_id": p.get("site_id", ""),
                        "price_schedule_id": p.get("price_schedule_id", docs_by_profile.get("C01", "")),
                        "delivery_basis": p.get("delivery_basis", "DAP Plant"),
                        "quality_schedule_id": p.get("quality_schedule_id", docs_by_profile.get("G06", "")),
                    }
                )
            )
        return rows, refs

    # G06 Quality Assurance Agreement
    if profile_id == "G06":
        if tkey == "schedule":
            rows = []
            for p in products:
                refs.append(p["product_id"])
                rows.append(
                    _project(
                        {
                            "product_id": p["product_id"],
                            "revision": p["part_revision"],
                            "inspection_plan_id": p.get("inspection_plan_id", "IP-STD-01"),
                            "certificate_type": p.get("certificate_type", "MATERIAL_TEST_REPORT"),
                        }
                    )
                )
            return rows, refs
        if tkey == "remedies":
            raw_rem = schedules.get("quality_remedies", [])
            return [_project(r) for r in raw_rem], []

    # C01 Pricing Schedule — CRITICAL: historical original schedule includes ONLY rows owned by this doc!
    if profile_id == "C01":
        if tkey == "schedule":
            all_rows = schedules.get("price_rows", [])
            own_rows = [r for r in all_rows if r.get("document", doc["doc_id"]) == doc["doc_id"]]
            rows = []
            for r in own_rows:
                refs.append(r["price_row_id"])
                rows.append(
                    _project(
                        {
                            "product_id": r["product_id"],
                            "part_revision": r["part_revision"],
                            "site_id": r["site_id"],
                            "uom": r["uom"],
                            "unit_price": format_money(r["rate"]),
                            "currency": r["currency"],
                            "valid_from": format_date_display(r["from"]),
                            "valid_to": _inclusive_last_day(r["to_exclusive"]),
                        }
                    )
                )
            return rows, refs
        if tkey == "exceptions":
            exc = schedules.get("price_exceptions", [])
            return [_project(r) for r in exc], []

    # L01 Amendment — only rows superseded by this amendment
    if profile_id == "L01" and tkey == "schedule":
        all_rows = schedules.get("price_rows", [])
        by_id = {r["price_row_id"]: r for r in all_rows}
        new_rows = [r for r in all_rows if r.get("document") == doc["doc_id"] and r.get("supersedes_row_id")]
        rows = []
        for nr in new_rows:
            prior = by_id.get(nr["supersedes_row_id"])
            prior_val = f"{prior['currency']} {format_money(prior['rate'])}/{prior['uom']}" if prior else "N/A"
            new_val = f"{nr['currency']} {format_money(nr['rate'])}/{nr['uom']}"
            refs.extend([nr["supersedes_row_id"], nr["price_row_id"]])
            rows.append(
                _project(
                    {
                        "row_ref": nr["supersedes_row_id"],
                        "scope_id": f"{nr['product_id']}/{nr['part_revision']}/{nr['site_id']}",
                        "prior_value": prior_val,
                        "new_value": new_val,
                        "applicability_event": nr["basis"],
                        "effective_from": format_date_display(nr["from"]),
                    }
                )
            )
        return rows, refs

    # C03 Rebate Agreement
    if profile_id == "C03" and tkey == "schedule":
        reb = schedules.get("rebate")
        if not reb:
            return [], []
        return [
            _project(
                {
                    "period_start": format_date_display(reb["period_from"]),
                    "period_end": _inclusive_last_day(reb["period_to_exclusive"]),
                    "threshold": format_money(reb["threshold"]),
                    "rate_pct": f"{reb['rate_pct']}%",
                    "currency": reb.get("currency", config["currency"]),
                    "calculation_method": str(reb.get("method", "RETROSPECTIVE")).upper(),
                }
            )
        ], []

    # S01 Master Services Agreement
    if profile_id == "S01":
        if tkey == "schedule":
            sows = schedules.get("sow_summary", [])
            refs = [s["sow_id"] for s in sows if "sow_id" in s]
            return [_project(s) for s in sows], refs
        if tkey == "approvals":
            return [_project(a) for a in schedules.get("service_approvals", [])], []

    # S02 Statement of Work
    if profile_id == "S02":
        if tkey == "schedule":
            staff = schedules.get("staffing", [])
            return [_project(s) for s in staff], []
        if tkey == "deliverables":
            return [_project(d) for d in schedules.get("deliverables", [])], []

    # S05 Non-Comprehensive Maintenance Contract
    if profile_id == "S05":
        if tkey == "schedule":
            rates = schedules.get("service_rates", [])
            refs = [r["rate_id"] for r in rates]
            return [
                _project(
                    {
                        "role_code": r["role_code"],
                        "activity_code": r.get("activity_code", "MAINT"),
                        "rate": format_money(r["rate"]),
                        "uom": r["uom"],
                        "currency": r["currency"],
                    }
                )
                for r in rates
            ], refs
        if tkey == "extras":
            return [_project(e) for e in schedules.get("service_extras", [])], []

    # C02 Service Rate Card
    if profile_id == "C02":
        if tkey == "schedule":
            rates = schedules.get("service_rates", [])
            refs = [r["rate_id"] for r in rates]
            return [
                _project(
                    {
                        "role_code": r["role_code"],
                        "activity_code": r.get("activity_code", "MAINT"),
                        "rate": format_money(r["rate"]),
                        "uom": r["uom"],
                        "currency": r["currency"],
                        "valid_from": format_date_display(r["from"]),
                        "valid_to": _inclusive_last_day(r["to_exclusive"]),
                    }
                )
                for r in rates
            ], refs
        if tkey == "premiums":
            return [_project(p) for p in schedules.get("service_premiums", [])], []

    # S03 Availability SLA
    if profile_id == "S03":
        if tkey == "schedule":
            sla = schedules.get("sla", {})
            rows = sla.get("metrics", [])
            return [_project(m) for m in rows], [m["asset_id"] for m in rows if "asset_id" in m]
        if tkey == "credit_bands":
            sla = schedules.get("sla", {})
            return [_project(b) for b in sla.get("credit_bands", [])], []

    # G05 Equipment Purchase Agreement
    if profile_id == "G05":
        if tkey == "schedule":
            assets = config.get("equipment_assets", [])
            refs = [a["asset_id"] for a in assets]
            return [
                _project(
                    {
                        "asset_id": a["asset_id"],
                        "model": a.get("model", ""),
                        "serial_number": a.get("serial_number", ""),
                        "site_id": a.get("site_id", ""),
                        "install_due": format_date_display(a.get("install_due")),
                        "acceptance_criteria": a.get("acceptance_criteria", "SAT pass"),
                        "warranty_months": str(a.get("warranty_months", schedules.get("warranty", {}).get("warranty_months", ""))),
                    }
                )
                for a in assets
            ], refs
        if tkey == "milestones":
            ms = doc.get("milestones") or schedules.get("milestones", [])
            return [_project(m) for m in ms], [m["milestone_id"] for m in ms if "milestone_id" in m]

    # C05 Warranty Agreement
    if profile_id == "C05":
        w = schedules.get("warranty")
        if tkey == "schedule" and w:
            refs = [w["asset_id"]]
            return [
                _project(
                    {
                        "asset_or_product_id": w["asset_id"],
                        "commissioning_ref": w.get("commissioning_ref", "Pending Commissioning Certificate"),
                        "start_event": w.get("start_event", "COMMISSIONING"),
                        "duration_months": str(w["warranty_months"]),
                        "covered_causes": "; ".join(w.get("covered_causes", [])),
                        "exclusions": "; ".join(w.get("excluded_causes", [])),
                        "notice_days": str(w["notice_days"]),
                        "remedy_type": w.get("remedy_type", "REPAIR_OR_REPLACE"),
                    }
                )
            ], refs
        if tkey == "remedies" and w:
            return [_project(r) for r in w.get("remedies", [])], []

    return [], []


def bind_tables(
    profile_id: str,
    template_meta: dict[str, Any],
    doc: dict[str, Any],
    config: dict[str, Any],
) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    """Bind all tables declared by the chosen template layout."""
    tables: dict[str, list[dict[str, Any]]] = {}
    all_refs: list[str] = []
    for tspec in template_meta["tables"]:
        rows, refs = _rows_for_table(profile_id, tspec, doc, config)
        if not rows and not tspec["optional"]:
            raise DocumentMakerError(
                "R12_MISSING_REQUIRED_TABLE",
                f"Template '{template_meta['template_id']}' requires non-empty table '{tspec['data_key']}' for doc '{doc['doc_id']}'",
            )
        if rows:
            tables[tspec["data_key"]] = rows
            all_refs.extend(refs)
    return tables, all_refs
