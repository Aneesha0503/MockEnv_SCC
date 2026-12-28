"""Phase 4 bridge: generates real Document Maker evidence DOCX/PDFs when a lifecycle trigger fires."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.doc_maker import render_evidence


def _load_pack_facts(storage_root: Path, pack_id: str) -> dict[str, Any]:
    dm_root = Path(storage_root) / "doc_maker"
    if not dm_root.is_dir():
        return {}
    for child in dm_root.iterdir():
        fp = child / "contract_facts.json"
        if child.is_dir() and fp.is_file():
            facts = json.loads(fp.read_text(encoding="utf-8"))
            if facts.get("pack_id") == pack_id:
                return facts
    return {}


def maybe_generate_trigger_evidence(
    storage_root: Path,
    lifecycle: dict[str, Any],
    trigger_code: str,
    evidence_profile: str | None,
    seq: int,
) -> dict[str, Any] | None:
    """Render a supporting DOCX+PDF via Document Maker for supported evidence profiles."""
    if evidence_profile not in {"E01", "E04", "E05", "E11", "E13", "E18"}:
        return None
    facts = _load_pack_facts(storage_root, lifecycle["pack_id"])
    buyer = facts.get("buyer", {})
    supplier = facts.get("supplier", {})
    currency = facts.get("currency", "INR")
    products = facts.get("products", [])
    price_rows = facts.get("schedules", {}).get("price_rows", [])
    srv_rates = facts.get("schedules", {}).get("service_rates", [])
    today = datetime.now(timezone.utc).date().isoformat()
    doc_id = f"{lifecycle['lifecycle_id']}-{evidence_profile}-{seq:02d}"

    ctx = {
        "issuer_name": buyer.get("legal_name", "Kaveri Auto Works Private Limited"),
        "buyer_name": buyer.get("legal_name", "Kaveri Auto Works Private Limited"),
        "supplier_name": supplier.get("legal_name", lifecycle["supplier_name"]),
        "supplier_id": supplier.get("party_id", "SUP-001"),
        "contract_id": lifecycle["contract_id"],
    }

    prod = products[0] if products else {"product_id": "ITEM-01", "part_revision": "R1", "uom": "EA", "site_id": "PLANT-A"}
    unit_rate = str(price_rows[0]["rate"]) if price_rows else (str(srv_rates[0]["rate"]) if srv_rates else "500.00")

    event_record: dict[str, Any] | None = None
    template_id: str | None = None

    if evidence_profile == "E01":
        template_id = "E01-A"
        event_record = {
            "event_record_id": doc_id,
            "doc_id": doc_id,
            "fields": {
                "po_id": doc_id,
                "po_date": today,
                "buyer_id": buyer.get("party_id", "KAW-BUY-01"),
                "site_id": prod.get("site_id", "PLANT-A"),
                "currency": currency,
                "price_schedule_id": f"{lifecycle['contract_id']}-PRICE",
            },
            "tables": {
                "lines": [
                    {
                        "po_line_id": "POL-1",
                        "product_id": prod["product_id"],
                        "part_revision": prod.get("part_revision", "R1"),
                        "ordered_qty": "100",
                        "uom": prod.get("uom", "EA"),
                        "unit_price": unit_rate,
                        "delivery_due": today,
                        "net_amount": f"{float(unit_rate) * 100:.2f}",
                    }
                ]
            },
        }
    elif evidence_profile == "E04":
        template_id = "E04-A"
        event_record = {
            "event_record_id": doc_id,
            "doc_id": doc_id,
            "fields": {
                "grn_id": doc_id,
                "receipt_datetime": f"{today} 10:00 UTC",
                "site_id": prod.get("site_id", "PLANT-A"),
                "po_id": f"{lifecycle['lifecycle_id']}-E01",
                "asn_id": f"{lifecycle['lifecycle_id']}-ASN",
                "received_by": "Receiving Store Lead",
            },
            "tables": {
                "lines": [
                    {
                        "grn_line_id": "GRL-1",
                        "po_line_id": "POL-1",
                        "product_id": prod["product_id"],
                        "batch_no": f"B-{seq:03d}",
                        "received_qty": "100",
                        "uom": prod.get("uom", "EA"),
                        "receipt_status": "RECEIVED",
                    }
                ]
            },
        }
    elif evidence_profile == "E05":
        template_id = "E05-A"
        event_record = {
            "event_record_id": doc_id,
            "doc_id": doc_id,
            "fields": {
                "inspection_id": doc_id,
                "grn_id": f"{lifecycle['lifecycle_id']}-GRN",
                "site_id": prod.get("site_id", "PLANT-A"),
                "inspection_date": today,
                "inspection_plan_id": prod.get("inspection_plan_id", "IP-STD-01"),
                "inspector_id": "INS-01",
                "disposition_approval": "Quality Lead",
            },
            "tables": {
                "lines": [
                    {
                        "inspection_line_id": "QIL-1",
                        "grn_line_id": "GRL-1",
                        "product_id": prod["product_id"],
                        "batch_no": f"B-{seq:03d}",
                        "inspected_qty": "100",
                        "accepted_qty": "100",
                        "rejected_qty": "0",
                        "held_qty": "0",
                        "uom": prod.get("uom", "EA"),
                        "defect_code": "NONE",
                        "disposition": "ACCEPTED",
                    }
                ]
            },
        }
    elif evidence_profile == "E11":
        template_id = "E11-B"
        ctx["issuer_name"] = supplier.get("legal_name", lifecycle["supplier_name"])
        total = f"{float(unit_rate) * 100:.2f}"
        event_record = {
            "event_record_id": doc_id,
            "doc_id": doc_id,
            "fields": {
                "invoice_id": doc_id,
                "po_id": f"{lifecycle['lifecycle_id']}-PO",
                "invoice_date": today,
                "currency": currency,
                "billing_model": "UNIT_PRICE",
                "net_total": total,
                "tax_total": "0.00",
                "gross_total": total,
            },
            "tables": {
                "lines": [
                    {
                        "invoice_line_id": "INVL-1",
                        "po_line_id": "POL-1",
                        "product_or_activity_id": prod["product_id"],
                        "quantity": "100",
                        "uom": prod.get("uom", "EA"),
                        "unit_rate": unit_rate,
                        "net_amount": total,
                        "tax_amount": "0.00",
                    }
                ]
            },
        }
    elif evidence_profile == "E13":
        template_id = "E13-A"
        ctx["issuer_name"] = supplier.get("legal_name", lifecycle["supplier_name"])
        event_record = {
            "event_record_id": doc_id,
            "doc_id": doc_id,
            "fields": {
                "credit_memo_id": doc_id,
                "related_invoice_id": f"{lifecycle['lifecycle_id']}-INV",
                "claim_id": f"{lifecycle['lifecycle_id']}-CLM",
                "issue_date": today,
                "posting_date": today,
                "currency": currency,
                "status": "ISSUED",
                "credit_total": "150000.00",
            },
            "tables": {
                "lines": [
                    {
                        "credit_line_id": "CML-1",
                        "original_line_id": "INVL-1",
                        "reason_code": trigger_code,
                        "net_credit": "150000.00",
                        "tax_credit": "0.00",
                        "applied_amount": "0.00",
                        "settlement_date": "",
                    }
                ]
            },
        }
    elif evidence_profile == "E18":
        template_id = "E18-A"
        ctx["issuer_name"] = supplier.get("legal_name", lifecycle["supplier_name"])
        event_record = {
            "event_record_id": doc_id,
            "doc_id": doc_id,
            "fields": {
                "timesheet_id": doc_id,
                "worker_id": "WRK-01",
                "provider_id": supplier.get("party_id", "SUP-002"),
                "role_code": "TECH",
                "period_start": today,
                "period_end": today,
                "approved_by": "Plant Maintenance Lead",
                "approval_date": today,
            },
            "tables": {
                "lines": [
                    {
                        "time_entry_id": f"TE-{seq:03d}",
                        "work_order_id": f"{lifecycle['lifecycle_id']}-WO",
                        "activity_id": "MAINT-PM",
                        "work_date": today,
                        "start_time": "08:00",
                        "end_time": "16:30",
                        "break_minutes": "30",
                        "billable_hours": "8.00",
                        "approval_status": "APPROVED",
                    }
                ]
            },
        }

    if event_record is None:
        return None
    out_dir = Path(storage_root) / "doc_maker" / "evidence"
    res = render_evidence(
        document_profile=evidence_profile,
        event_record=event_record,
        contract_context=ctx,
        out_dir=out_dir,
        template_id=template_id,
        convert_pdf=True,
    )
    return {
        "doc_id": res.doc_id,
        "docx_url": f"/api/v1/admin/doc-maker/packs/evidence/documents/{res.doc_id}/docx",
        "pdf_url": (
            f"/api/v1/admin/doc-maker/packs/evidence/documents/{res.doc_id}/pdf"
            if res.pdf_path
            else None
        ),
    }
