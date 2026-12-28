"""Explicit declarative rule tables for profile/layout/clause selection (R01–R15)."""

from __future__ import annotations

import hashlib
from typing import Any

from app.doc_maker.models import DocumentMakerError, LibraryIndex


# Ordered layout preferences per document profile, with explicit compatibility checks.
# A layout is chosen only if its required facts exist in the business configuration.
PROFILE_LAYOUT_RULES: dict[str, list[dict[str, Any]]] = {
    "G01": [
        {
            "template_id": "G01-C",
            "requires_keys": ["products"],
            "reason": "Structured master supply agreement with site-scoped product schedule",
        },
        {
            "template_id": "G01-A",
            "requires_keys": ["products"],
            "reason": "Standard master supply agreement layout with quality & delivery schedule",
        },
    ],
    "G06": [
        {
            "template_id": "G06-B",
            "requires_keys": ["products"],
            "reason": "Quality assurance agreement with inspection plan, certificate gates & remedies table",
        },
    ],
    "C01": [
        {
            "template_id": "C01-B",
            "requires_keys": ["price_rows"],
            "reason": "Product and pricing schedule with revision, site, UOM, validity window & exceptions table",
        },
        {
            "template_id": "C01-A",
            "requires_keys": ["price_rows"],
            "reason": "Standard pricing schedule layout",
        },
    ],
    "L01": [
        {
            "template_id": "L01-B",
            "requires_keys": ["amends_row_ids"],
            "reason": "Scoped contract amendment identifying prior/new values, applicability event & effective date",
        },
    ],
    "C03": [
        {
            "template_id": "C03-B",
            "requires_keys": ["rebate"],
            "reason": "Single-threshold volume rebate agreement matching configured period, threshold, rate & method",
        },
    ],
    "S01": [
        {
            "template_id": "S01-B",
            "requires_keys": ["sow_summary"],
            "reason": "Master services agreement with incorporated SOW register and approvals table",
        },
    ],
    "S02": [
        {
            "template_id": "S02-B",
            "requires_keys": ["staffing"],
            "reason": "Statement of work with shift coverage, qualifications & deliverables table",
        },
    ],
    "S05": [
        {
            "template_id": "S05-B",
            "requires_keys": ["service_rates"],
            "reason": "Non-comprehensive maintenance contract with role/activity rate table & extras table",
        },
    ],
    "C02": [
        {
            "template_id": "C02-B",
            "requires_keys": ["service_rates"],
            "reason": "Service rate card with role, activity, effective window & optional premiums table",
        },
    ],
    "S03": [
        {
            "template_id": "S03-B",
            "requires_keys": ["sla"],
            "reason": "Availability SLA with calendar, metric definition & optional credit bands table",
        },
    ],
    "G05": [
        {
            "template_id": "G05-B",
            "requires_keys": ["equipment_assets", "milestones"],
            "reason": "Equipment purchase agreement with milestone billing & deliverable schedule",
        },
        {
            "template_id": "G05-A",
            "requires_keys": ["equipment_assets"],
            "reason": "Equipment purchase agreement without milestone fees (selected because no milestones supplied)",
        },
    ],
    "C05": [
        {
            "template_id": "C05-B",
            "requires_keys": ["warranty"],
            "reason": "Commissioning-based warranty agreement with asset coverage & remedies table",
        },
        {
            "template_id": "C05-A",
            "requires_keys": ["warranty"],
            "reason": "Standard warranty and cost recovery agreement layout",
        },
    ],
}


# Explicit clause variant -> template section mapping (R05, R08).
CLAUSE_SECTION_ROUTES: dict[tuple[str, str], str] = {
    ("C01", "GD01-V01"): "price_applicability_event",
    ("G01", "GD01-V01"): "commercial_terms",
    ("G01", "GD05-V01"): "delivery_and_acceptance",
    ("L01", "RC07-V01"): "scope_of_revised_rows",
    ("G06", "GD05-V01"): "inspection_and_release",
    ("G06", "GD06-V01"): "nonconformance_notification",
    ("G06", "GD07-V01"): "replacement_and_cost_allocation",
    ("G06", "GD08-V01"): "controlled_specification_and_certificates",
    ("C03", "RC01-V01"): "threshold_and_rate",
    ("C03", "RC02-V01"): "credit_settlement_and_exceptions",
    ("C03", "RC10-V01"): "credit_settlement_and_exceptions",
    ("C02", "SV01-V01"): "rate_applicability_and_unit",
    ("S05", "SV02-V01"): "labor_hours_and_eligibility",
    ("S02", "SV07-V01"): "coverage_shifts_and_qualifications",
    ("S03", "SV06-V01"): "availability_metric_definition",
    ("C05", "RC03-V01"): "asset_coverage_and_start_event",
    ("C05", "RC04-V01"): "repair_replacement_or_settlement",
    ("C05", "RC10-V01"): "repair_replacement_or_settlement",
}


# Required semantic blocks attached to each (profile_id, section_key).
# Every section gets coherent, substantive reusable prose blocks combined with bound clauses.
SECTION_CONTENT_BLOCKS: dict[tuple[str, str], list[str]] = {
    # G01-C Master Supply Agreement
    ("G01", "agreement_scope_and_duration"): [
        "g01_scope_purpose",
        "g01_term_and_renewal",
        "g01_definitions_summary",
    ],
    ("G01", "order_formation_and_releases"): [
        "g01_po_formation",
        "g01_document_hierarchy",
    ],
    ("G01", "delivery_and_acceptance"): [
        "g01_delivery_packaging",
        "g01_receiving_and_acceptance",
    ],
    ("G01", "commercial_terms"): [
        "g01_pricing_incorporation",
        "g01_invoicing_and_currency",
    ],
    ("G01", "quality_remedies_and_exceptions"): [
        "g01_quality_incorporation",
        "g01_nonconformance_and_remedies",
    ],
    ("G01", "changes_and_notices"): [
        "g01_authorized_changes",
        "g01_notices_and_records",
    ],
    # G01-A fallback layout sections
    ("G01", "goods_schedule"): ["g01_scope_purpose", "g01_definitions_summary"],
    ("G01", "contract_order_and_precedence"): ["g01_po_formation", "g01_document_hierarchy"],
    ("G01", "agreed_term"): ["g01_term_and_renewal"],
    ("G01", "acceptance_and_payment"): ["g01_receiving_and_acceptance", "g01_invoicing_and_currency"],
    ("G01", "quality_and_warranty"): ["g01_quality_incorporation", "g01_nonconformance_and_remedies"],
    ("G01", "authorized_change"): ["g01_authorized_changes", "g01_notices_and_records"],
    # G06-B Quality Assurance Agreement
    ("G06", "controlled_specification_and_certificates"): [
        "g06_spec_control",
        "g06_certificate_requirements",
    ],
    ("G06", "inspection_and_release"): [
        "g06_incoming_inspection",
        "g06_disposition_categories",
    ],
    ("G06", "deviations_and_acceptance"): [
        "g06_deviation_procedure",
    ],
    ("G06", "nonconformance_notification"): [
        "g06_ncr_notification",
    ],
    ("G06", "replacement_and_cost_allocation"): [
        "g06_replacement_workflow",
        "g06_cost_responsibility",
    ],
    ("G06", "corrective_action_and_escalation"): [
        "g06_corrective_action_8d",
        "g06_record_retention",
    ],
    # C01-B / C01-A Pricing Schedule
    ("C01", "incorporation_and_scope"): [
        "c01_incorporation",
        "c01_schedule_scope",
    ],
    ("C01", "price_applicability_event"): [
        "c01_basis_event_context",
    ],
    ("C01", "currency_and_units"): [
        "c01_currency_uom_rounding",
    ],
    ("C01", "approval_and_version_control"): [
        "c01_version_control",
    ],
    # L01-B Amendment
    ("L01", "background_and_referenced_instrument"): [
        "l01_background",
    ],
    ("L01", "scope_of_revised_rows"): [
        "l01_scoped_replacement",
    ],
    ("L01", "effective_event_and_approval"): [
        "l01_effective_event",
    ],
    ("L01", "unchanged_terms_and_exceptions"): [
        "l01_unchanged_terms",
    ],
    # C03-B Volume Rebate Agreement
    ("C03", "eligible_purchases_and_exclusions"): [
        "c03_eligibility_scope",
        "c03_exclusions",
    ],
    ("C03", "threshold_and_rate"): [
        "c03_threshold_mechanics",
    ],
    ("C03", "calculation_and_review"): [
        "c03_review_reconciliation",
    ],
    ("C03", "credit_settlement_and_exceptions"): [
        "c03_settlement_discharge",
        "c03_survival_and_records",
    ],
    # S01-B Master Services Agreement
    ("S01", "contract_scope"): [
        "s01_scope_purpose",
        "s01_definitions",
    ],
    ("S01", "work_authorization_and_incorporated_sows"): [
        "s01_work_authorization",
        "s01_sow_hierarchy",
    ],
    ("S01", "delivery_and_acceptance"): [
        "s01_service_acceptance",
        "s01_site_access_safety",
    ],
    ("S01", "commercial_model_and_invoicing"): [
        "s01_commercial_model",
        "s01_invoicing_evidence",
    ],
    ("S01", "change_approval_and_notices"): [
        "s01_change_control",
        "s01_notices",
    ],
    ("S01", "effective_term_and_closure"): [
        "s01_term_and_closure",
    ],
    # S02-B Statement of Work
    ("S02", "service_objectives_and_site_scope"): [
        "s02_objectives",
    ],
    ("S02", "included_and_excluded_tasks"): [
        "s02_included_excluded",
    ],
    ("S02", "coverage_shifts_and_qualifications"): [
        "s02_shift_coverage",
    ],
    ("S02", "substitute_and_dependency_management"): [
        "s02_substitutes_and_dependencies",
    ],
    ("S02", "deliverable_and_acceptance_evidence"): [
        "s02_deliverables_acceptance",
    ],
    ("S02", "change_and_handover"): [
        "s02_change_and_handover",
    ],
    # S05-B Non-Comprehensive Maintenance Contract
    ("S05", "authorized_maintenance_scope"): [
        "s05_scope",
    ],
    ("S05", "labor_hours_and_eligibility"): [
        "s05_labor_time_basis",
    ],
    ("S05", "approval_and_acceptance_evidence"): [
        "s05_approvals_evidence",
    ],
    ("S05", "spares_and_reimbursable_costs"): [
        "s05_spares_separation",
    ],
    ("S05", "invoices_and_settlement"): [
        "s05_invoicing",
    ],
    ("S05", "duration_and_changes"): [
        "s05_duration_changes",
    ],
    # C02-B Service Rate Card
    ("C02", "applicable_service_engagement"): [
        "c02_engagement",
    ],
    ("C02", "rate_applicability_and_unit"): [
        "c02_rate_basis",
    ],
    ("C02", "activity_and_premium_eligibility"): [
        "c02_premiums_policy",
    ],
    ("C02", "approval_and_validity"): [
        "c02_approval_validity",
    ],
    # S03-B Availability SLA
    ("S03", "measurement_scope_and_calendar"): [
        "s03_scope_calendar",
    ],
    ("S03", "availability_metric_definition"): [
        "s03_metric_context",
    ],
    ("S03", "eligible_downtime_and_exclusions"): [
        "s03_exclusions",
    ],
    ("S03", "evidence_and_review"): [
        "s03_evidence_review",
    ],
    ("S03", "remedies_and_dispute_handling"): [
        "s03_remedies_dispute",
    ],
    # G05-A / G05-B Equipment Purchase Agreement
    ("G05", "equipment_scope"): ["g05_scope_register", "g05_specifications"],
    ("G05", "delivery"): ["g05_delivery_logistics"],
    ("G05", "installation"): ["g05_installation_readiness"],
    ("G05", "acceptance_test"): ["g05_acceptance_testing"],
    ("G05", "commissioning"): ["g05_commissioning_record"],
    ("G05", "warranty"): ["g05_warranty_reference"],
    ("G05", "handover"): ["g05_handover_docs"],
    ("G05", "equipment_and_installation_scope"): ["g05_scope_register", "g05_specifications"],
    ("G05", "delivery_and_site_readiness"): ["g05_delivery_logistics"],
    ("G05", "installation_and_commissioning"): ["g05_installation_readiness", "g05_commissioning_record"],
    ("G05", "testing_and_acceptance"): ["g05_acceptance_testing"],
    ("G05", "milestone_billing"): ["g05_milestone_billing"],
    ("G05", "warranty_and_handover"): ["g05_warranty_reference", "g05_handover_docs"],
    # C05-B / C05-A Warranty Agreement
    ("C05", "asset_coverage_and_start_event"): ["c05_coverage_start"],
    ("C05", "covered_causes_and_exclusions"): ["c05_causes_and_exclusions"],
    ("C05", "claim_notification_and_evidence"): ["c05_notice_evidence"],
    ("C05", "supplier_attribution_and_approval"): ["c05_attribution_approval"],
    ("C05", "repair_replacement_or_settlement"): ["c05_remedy_context"],
    ("C05", "acceptance_and_closure"): ["c05_closure_survival"],
    ("C05", "coverage_events"): ["c05_coverage_start"],
    ("C05", "scope"): ["c05_causes_and_exclusions"],
    ("C05", "exclusions"): ["c05_causes_and_exclusions"],
    ("C05", "attribution"): ["c05_attribution_approval"],
    ("C05", "notice"): ["c05_notice_evidence"],
    ("C05", "claim_approval"): ["c05_attribution_approval"],
    ("C05", "capped_remedy"): ["c05_remedy_context"],
    ("C05", "closure"): ["c05_closure_survival"],
}


def deterministic_pick_index(seed: int, key: str, count: int) -> int:
    """Choose a stable pseudo-random index from (seed, key) without affecting global RNG state."""
    if count <= 1:
        return 0
    digest = hashlib.sha256(f"{seed}:{key}".encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % count


def _available_fact_keys(doc: dict[str, Any], config: dict[str, Any]) -> set[str]:
    keys: set[str] = set()
    schedules = config.get("schedules", {})
    for k, v in schedules.items():
        if v:
            keys.add(k)
    if config.get("products"):
        keys.add("products")
    if config.get("equipment_assets"):
        keys.add("equipment_assets")
    if doc.get("amends_row_ids"):
        keys.add("amends_row_ids")
    if doc.get("milestones") or schedules.get("milestones"):
        keys.add("milestones")
    if doc.get("sow_summary") or schedules.get("sow_summary"):
        keys.add("sow_summary")
    return keys


def select_layout_for_document(
    doc: dict[str, Any],
    config: dict[str, Any],
    libs: LibraryIndex,
    seed: int = 42,
) -> tuple[str, str]:
    """Select a compatible template layout for a document (R03, R14).

    Respects an explicit template_id override only if it is compatible with supplied facts.
    """
    profile_id = doc["profile_id"]
    avail = _available_fact_keys(doc, config)
    candidates = PROFILE_LAYOUT_RULES.get(profile_id)
    if not candidates:
        raise DocumentMakerError(
            "R03_UNSUPPORTED_PROFILE",
            f"No business-ready layout rule configured for profile '{profile_id}'",
        )

    preferred = doc.get("template_id")
    if preferred:
        if preferred not in libs.templates_by_id:
            raise DocumentMakerError("R03_UNKNOWN_TEMPLATE", f"Unknown template_id '{preferred}'")
        rule = next((r for r in candidates if r["template_id"] == preferred), None)
        if rule is not None:
            missing = [k for k in rule["requires_keys"] if k not in avail]
            if not missing:
                return preferred, f"Explicitly requested layout {preferred}: {rule['reason']}"
            # Do NOT force incompatible layout; fall through to compatible alternative with clear reason!
            for alt in candidates:
                alt_missing = [k for k in alt["requires_keys"] if k not in avail]
                if not alt_missing and alt["template_id"] != preferred:
                    return (
                        alt["template_id"],
                        f"Fallback from {preferred} (missing {missing}) to compatible {alt['template_id']}: {alt['reason']}",
                    )
            raise DocumentMakerError(
                "R03_INCOMPATIBLE_LAYOUT",
                f"Template '{preferred}' requires {missing}, and no compatible alternative is available for '{doc['doc_id']}'",
            )

    eligible = [r for r in candidates if all(k in avail for k in r["requires_keys"])]
    if not eligible:
        raise DocumentMakerError(
            "R03_NO_COMPATIBLE_LAYOUT",
            f"No compatible layout for profile '{profile_id}' (doc '{doc['doc_id']}'); available fact keys: {sorted(avail)}",
        )
    # Deterministic seed choice among compatible layouts only when config permits layout variation
    if config.get("allow_layout_variation", False) and len(eligible) > 1:
        chosen = eligible[deterministic_pick_index(seed, f"layout:{doc['doc_id']}", len(eligible))]
    else:
        chosen = eligible[0]
    return chosen["template_id"], chosen["reason"]


def resolve_clause_section(profile_id: str, variant_id: str, template_meta: dict[str, Any], override: str | None = None) -> str:
    """Resolve the exact section_key inside the chosen template for a semantic clause."""
    sec_keys = [s["data_key"] for s in template_meta["sections"]]
    if override and override in sec_keys:
        return override
    mapped = CLAUSE_SECTION_ROUTES.get((profile_id, variant_id))
    if mapped and mapped in sec_keys:
        return mapped
    # Fallback only if explicitly mapped alternative exists
    raise DocumentMakerError(
        "R08_UNMAPPED_CLAUSE_SECTION",
        f"Cannot route clause variant '{variant_id}' into any section of template '{template_meta['template_id']}' (available: {sec_keys})",
    )
