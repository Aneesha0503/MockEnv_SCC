"""Configuration validation and source-data integrity verification."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import jsonschema
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.documents import verify_document_file
from app.models import (
    Claim,
    Completion,
    Contract,
    ContractFact,
    ContractVersion,
    CreditNote,
    Document,
    DocumentLink,
    Email,
    Inspection,
    Invoice,
    InvoiceLine,
    PoLine,
    PurchaseOrder,
    Receipt,
    ReplacementRequest,
    ServiceEntry,
    SettlementAgreement,
    TimeEntry,
    WorkOrder,
)

D = Decimal


def canonical_json_sha256(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def quantize_money(value: Decimal | str | int) -> Decimal:
    return D(str(value)).quantize(D("0.01"), rounding=ROUND_HALF_UP)


def load_canonical_config(handoff_dir: Path) -> dict[str, Any]:
    return json.loads((handoff_dir / "fixtures" / "config.json").read_text(encoding="utf-8"))


def validate_config_body(body: Any, handoff_dir: Path) -> dict[str, Any]:
    """Validate canonical (or custom_goods preview) config body without DB writes."""
    fixtures_dir = handoff_dir / "fixtures"
    canonical = json.loads((fixtures_dir / "config.json").read_text(encoding="utf-8"))
    if not isinstance(body, dict):
        return {
            "valid": False,
            "errors": [{"path": "$", "message": "Configuration body must be a JSON object"}],
            "warnings": [],
            "derived": {},
        }

    is_custom = body.get("mode") == "CUSTOM_GOODS"
    schema_file = "custom_goods.schema.json" if is_custom else "config.schema.json"
    schema = json.loads((fixtures_dir / schema_file).read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
    errors = [
        {"path": ".".join(map(str, err.absolute_path)) or "$", "message": err.message}
        for err in validator.iter_errors(body)
    ]
    warnings: list[str] = []
    if errors:
        return {"valid": False, "errors": errors, "warnings": warnings, "derived": {}}

    def fail(path: str, message: str) -> None:
        errors.append({"path": path, "message": message})

    derived: dict[str, Any] = {}
    if is_custom:
        if body["accepted_quantity"] > body["quantity"]:
            fail("accepted_quantity", "Cannot exceed ordered/received quantity")
        for key in ("contract_price", "po_price", "invoice_price"):
            val = D(body[key])
            if not D("0.01") <= val <= D("1000000"):
                fail(key, "Price must be between INR 0.01 and 1,000,000")
        t = datetime.fromisoformat(body["business_start"].replace("Z", "+00:00"))
        if not date(2025, 1, 1) <= t.date() <= date(2027, 12, 31):
            fail("business_start", "Use date in supported synthetic period 2025-2027")
        if not errors:
            derived = {
                "rejected_quantity": body["quantity"] - body["accepted_quantity"],
                "invoice_total": str(quantize_money(D(body["invoice_price"]) * body["quantity"])),
            }
    else:
        for k, v in canonical.items():
            if k != "event_rules" and body.get(k) != v:
                fail(
                    k,
                    "Canonical fixture constant; use custom goods mode for controlled variations",
                )
        goods = body["goods"]
        if D(goods["accepted_initial"]) > D(goods["ordered_quantity"]):
            fail("goods.accepted_initial", "Cannot exceed ordered quantity")
        h_start = date.fromisoformat(body["history_start"])
        h_end = date.fromisoformat(body["history_end"])
        if h_end < h_start:
            fail("history_end", "history_end must be on or after history_start")
        if not errors:
            derived = {
                "rejected_quantity": int(goods["ordered_quantity"]) - int(goods["accepted_initial"]),
                "stale_invoice_total_g01": str(
                    quantize_money(D(goods["stale_unit_price"]) * D(goods["ordered_quantity"]))
                ),
                "contract_amount_g01": str(
                    quantize_money(D(goods["contract_unit_price"]) * D(goods["ordered_quantity"]))
                ),
                "services_billed_amount": str(
                    quantize_money(D(body["services"]["hourly_rate"]) * D(body["services"]["billed_hours"]))
                ),
            }

    return {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "derived": derived if not errors else {},
    }


def verify_source_integrity(session: Session, storage_root: Path) -> dict[str, Any]:
    """Run structured source-internal integrity checks (never computes SCC findings/oracle)."""
    checks: list[dict[str, Any]] = []

    def record(name: str, passed: bool, message: str, violations: list[str] | None = None) -> None:
        checks.append(
            {
                "check": name,
                "status": "PASS" if passed else "FAIL",
                "message": message,
                "violations": violations or [],
            }
        )

    # 1. Invoice header total == sum(line_total) and >= 1 line
    bad_inv_totals = [
        row[0]
        for row in session.execute(
            text(
                """
                SELECT i.id FROM erp.invoices i
                LEFT JOIN erp.invoice_lines l ON l.invoice_id = i.id
                GROUP BY i.id, i.total
                HAVING i.total <> COALESCE(SUM(l.line_total), 0) OR COUNT(l.id) = 0
                ORDER BY i.id
                """
            )
        ).all()
    ]
    record(
        "invoice_total_matches_lines",
        not bad_inv_totals,
        "Every invoice header total equals the exact sum of its rounded lines",
        bad_inv_totals,
    )

    # 2. Invoice lines match parent invoice PO
    bad_inv_po = [
        row[0]
        for row in session.execute(
            text(
                """
                SELECT l.id FROM erp.invoice_lines l
                JOIN erp.invoices i ON i.id = l.invoice_id
                JOIN erp.po_lines p ON p.id = l.po_line_id
                WHERE p.po_id <> i.po_id
                ORDER BY l.id
                """
            )
        ).all()
    ]
    record(
        "invoice_lines_match_po",
        not bad_inv_po,
        "All invoice lines reference PO lines belonging to the invoice's PO",
        bad_inv_po,
    )

    # 3. PO supplier/plant match cited contract version's contract
    bad_po_ctx = [
        row[0]
        for row in session.execute(
            text(
                """
                SELECT p.id FROM erp.purchase_orders p
                JOIN clm.contract_versions v ON v.id = p.cited_version_id
                JOIN clm.contracts c ON c.id = v.contract_id
                WHERE c.supplier_id <> p.supplier_id OR c.plant_id <> p.plant_id
                ORDER BY p.id
                """
            )
        ).all()
    ]
    record(
        "po_contract_context",
        not bad_po_ctx,
        "Every PO supplier and plant agrees with its cited contract version's agreement",
        bad_po_ctx,
    )

    # 4. Contract versions do not overlap within same contract
    overlapping_versions = [
        f"{r[0]}:{r[1]}<->{r[2]}"
        for r in session.execute(
            text(
                """
                SELECT a.contract_id, a.id, b.id
                FROM clm.contract_versions a
                JOIN clm.contract_versions b
                  ON a.contract_id = b.contract_id AND a.id < b.id
                WHERE daterange(a.effective_from, a.effective_to, '[)')
                   && daterange(b.effective_from, b.effective_to, '[)')
                ORDER BY a.contract_id, a.id, b.id
                """
            )
        ).all()
    ]
    record(
        "contract_versions_non_overlapping",
        not overlapping_versions,
        "Effective date ranges within each contract are non-overlapping",
        overlapping_versions,
    )

    # 5. Receipt / inspection quantity & date consistency
    bad_inspections = [
        row[0]
        for row in session.execute(
            text(
                """
                SELECT q.id FROM qms.inspections q
                JOIN erp.receipts r ON r.id = q.receipt_id
                WHERE q.inspected_quantity <> r.quantity
                   OR q.accepted_quantity + q.rejected_quantity <> q.inspected_quantity
                   OR q.inspected_on < r.received_on
                ORDER BY q.id
                """
            )
        ).all()
    ]
    record(
        "inspection_quantity_and_date",
        not bad_inspections,
        "Inspection quantities equal receipt quantities and occur on/after receipt date",
        bad_inspections,
    )

    # 6. Replacement overfill check
    bad_repl = [
        row[0]
        for row in session.execute(
            text(
                """
                SELECT rr.id FROM qms.replacement_requests rr
                JOIN qms.replacement_receipts l ON l.request_id = rr.id
                JOIN qms.inspections q ON q.receipt_id = l.receipt_id
                GROUP BY rr.id, rr.requested_quantity
                HAVING SUM(q.accepted_quantity) > rr.requested_quantity
                ORDER BY rr.id
                """
            )
        ).all()
    ]
    record(
        "replacement_no_overfill",
        not bad_repl,
        "Accepted replacement receipts do not exceed requested replacement quantity",
        bad_repl,
    )

    # 7. Payment overapplication & context
    bad_pay_over = [
        row[0]
        for row in session.execute(
            text(
                """
                SELECT p.id FROM erp.payments p
                JOIN erp.payment_applications a ON a.payment_id = p.id
                GROUP BY p.id, p.amount
                HAVING SUM(a.amount) > p.amount
                ORDER BY p.id
                """
            )
        ).all()
    ]
    record(
        "payment_no_overapplication",
        not bad_pay_over,
        "Applied payment amounts do not exceed instrument amount",
        bad_pay_over,
    )

    bad_pay_ctx = [
        row[0]
        for row in session.execute(
            text(
                """
                SELECT a.id FROM erp.payment_applications a
                JOIN erp.payments p ON p.id = a.payment_id
                JOIN erp.invoices i ON i.id = a.invoice_id
                JOIN erp.purchase_orders o ON o.id = i.po_id
                WHERE p.supplier_id <> o.supplier_id
                   OR a.applied_on < p.paid_on
                   OR a.applied_on < i.invoice_on
                ORDER BY a.id
                """
            )
        ).all()
    ]
    record(
        "payment_context",
        not bad_pay_ctx,
        "Payment applications match invoice supplier and satisfy date ordering",
        bad_pay_ctx,
    )

    # 8. Private contract facts hash integrity
    bad_facts: list[str] = []
    for fact in session.scalars(select(ContractFact)).all():
        expected = canonical_json_sha256(fact.facts)
        if expected != fact.facts_sha256:
            bad_facts.append(fact.version_id)
    record(
        "contract_facts_hash",
        not bad_facts,
        "Persisted contract fact hashes match canonical JSON SHA-256",
        bad_facts,
    )

    # 9. Document link target existence
    target_models: dict[str, Any] = {
        "CONTRACT_VERSION": ContractVersion,
        "PO": PurchaseOrder,
        "RECEIPT": Receipt,
        "INSPECTION": Inspection,
        "REPLACEMENT": ReplacementRequest,
        "INVOICE": Invoice,
        "EMAIL": Email,
        "WORK_ORDER": WorkOrder,
        "TIME_ENTRY": TimeEntry,
        "SERVICE_ENTRY": ServiceEntry,
        "CLAIM": Claim,
        "CREDIT": CreditNote,
        "SETTLEMENT": SettlementAgreement,
    }
    bad_links: list[str] = []
    for link in session.scalars(select(DocumentLink)).all():
        model = target_models.get(link.target_kind)
        if model is None:
            bad_links.append(f"{link.document_id}:{link.target_kind}:{link.target_id} (unsupported target_kind)")
            continue
        if session.get(model, link.target_id) is None:
            bad_links.append(f"{link.document_id}:{link.target_kind}:{link.target_id}")
    record(
        "document_link_targets_exist",
        not bad_links,
        "Every DMS document link resolves to an existing source record",
        bad_links,
    )

    # 10. Stage 03 WFM/EAM integrity checks (only if Stage 03 tables exist)
    has_wfm = bool(
        session.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema='wfm' AND table_name='time_approvals')"
            )
        ).scalar()
    )
    if has_wfm:
        bad_appr = [
            r[0]
            for r in session.execute(
                text(
                    """
                    SELECT a.id FROM wfm.time_approvals a
                    JOIN wfm.time_entries e ON e.id = a.time_entry_id
                    WHERE a.approved_hours > e.hours OR a.approved_on < e.work_on
                    ORDER BY a.id
                    """
                )
            ).all()
        ]
        record(
            "wfm_time_approval_bounds",
            not bad_appr,
            "Approved hours do not exceed recorded hours and approval date >= work date",
            bad_appr,
        )
        bad_assign_date = [
            r[0]
            for r in session.execute(
                text(
                    """
                    SELECT e.id FROM wfm.time_entries e
                    JOIN wfm.assignments a ON a.id = e.assignment_id
                    WHERE e.work_on < a.starts_on OR e.work_on > a.ends_on
                    ORDER BY e.id
                    """
                )
            ).all()
        ]
        record(
            "wfm_time_entry_within_assignment",
            not bad_assign_date,
            "All time entries fall within their assignment date window",
            bad_assign_date,
        )
        bad_daily = [
            f"{r[0]}:{r[1]}"
            for r in session.execute(
                text(
                    """
                    SELECT a.resource_id, e.work_on FROM wfm.time_entries e
                    JOIN wfm.assignments a ON a.id = e.assignment_id
                    GROUP BY a.resource_id, e.work_on
                    HAVING SUM(e.hours) > 24
                    ORDER BY a.resource_id, e.work_on
                    """
                )
            ).all()
        ]
        record(
            "wfm_resource_daily_hours_cap",
            not bad_daily,
            "No resource exceeds 24 recorded hours on any single day",
            bad_daily,
        )

    # 11. Stage 04 recovery integrity checks (only if Stage 04 tables exist)
    has_recovery = bool(
        session.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema='erp' AND table_name='credit_applications')"
            )
        ).scalar()
    )
    if has_recovery:
        bad_cr_over = [
            r[0]
            for r in session.execute(
                text(
                    """
                    SELECT c.id FROM erp.credit_notes c
                    JOIN erp.credit_applications a ON a.credit_id = c.id
                    GROUP BY c.id, c.amount
                    HAVING SUM(a.amount) > c.amount
                    ORDER BY c.id
                    """
                )
            ).all()
        ]
        record(
            "credit_no_overapplication",
            not bad_cr_over,
            "Applied credit amounts do not exceed credit note face amount",
            bad_cr_over,
        )
        bad_cr_ctx = [
            r[0]
            for r in session.execute(
                text(
                    """
                    SELECT a.id FROM erp.credit_applications a
                    JOIN erp.credit_notes c ON c.id = a.credit_id
                    JOIN erp.invoices i ON i.id = a.invoice_id
                    JOIN erp.purchase_orders p ON p.id = i.po_id
                    WHERE c.supplier_id <> p.supplier_id OR a.applied_on < c.issued_on
                    ORDER BY a.id
                    """
                )
            ).all()
        ]
        record(
            "credit_context",
            not bad_cr_ctx,
            "Credit applications match invoice supplier and applied_on >= issued_on",
            bad_cr_ctx,
        )
        bad_set_over = [
            r[0]
            for r in session.execute(
                text(
                    """
                    SELECT s.id FROM erp.settlement_agreements s
                    JOIN erp.credit_notes c ON c.settlement_id = s.id
                    GROUP BY s.id, s.agreed_amount
                    HAVING SUM(c.amount) > s.agreed_amount
                    ORDER BY s.id
                    """
                )
            ).all()
        ]
        record(
            "settlement_no_overissue",
            not bad_set_over,
            "Issued credits do not exceed agreed settlement amount",
            bad_set_over,
        )
        bad_clm_over = [
            r[0]
            for r in session.execute(
                text(
                    """
                    SELECT c.id FROM erp.claims c
                    JOIN erp.settlement_agreements s ON s.claim_id = c.id
                    GROUP BY c.id, c.approved_amount
                    HAVING c.approved_amount IS NULL OR SUM(s.agreed_amount) > c.approved_amount
                    ORDER BY c.id
                    """
                )
            ).all()
        ]
        record(
            "claim_no_overagreement",
            not bad_clm_over,
            "Settlement agreements do not exceed approved claim amount",
            bad_clm_over,
        )
        bad_inv_over = [
            r[0]
            for r in session.execute(
                text(
                    """
                    WITH a AS (
                        SELECT invoice_id, amount FROM erp.payment_applications
                        UNION ALL
                        SELECT invoice_id, amount FROM erp.credit_applications
                    )
                    SELECT i.id FROM erp.invoices i
                    JOIN a ON a.invoice_id = i.id
                    GROUP BY i.id, i.total
                    HAVING SUM(a.amount) > i.total
                    ORDER BY i.id
                    """
                )
            ).all()
        ]
        record(
            "invoice_no_overapplication",
            not bad_inv_over,
            "Combined payment and credit applications do not exceed invoice total",
            bad_inv_over,
        )

    # 10. Stored document bytes exist and match SHA-256
    bad_docs: list[str] = []
    for doc in session.scalars(select(Document)).all():
        ok, err = verify_document_file(storage_root, doc.relative_path, doc.sha256)
        if not ok:
            bad_docs.append(f"{doc.id}: {err}")
    record(
        "document_files_integrity",
        not bad_docs,
        "Every registered DMS document exists under STORAGE_ROOT with matching SHA-256",
        bad_docs,
    )

    # Summary check
    all_passed = all(c["status"] == "PASS" for c in checks)
    return {
        "overall_status": "PASS" if all_passed else "FAIL",
        "checks_passed": sum(1 for c in checks if c["status"] == "PASS"),
        "checks_failed": sum(1 for c in checks if c["status"] == "FAIL"),
        "checks": checks,
    }
