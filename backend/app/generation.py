"""Domain-validated canonical fixture loader and document renderer for Stage 01."""

from __future__ import annotations

import json
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.documents import (
    extract_placeholders,
    read_template_file,
    render_pdf,
    substitute_template,
    write_document_atomic,
)
from app.errors import ApiError
from app.models import (
    Asset,
    Assignment,
    Claim,
    Completion,
    Contract,
    ContractFact,
    ContractVersion,
    CreditApplication,
    CreditNote,
    Document,
    DocumentLink,
    Email,
    EmailAttachment,
    Event,
    Inspection,
    Invoice,
    InvoiceLine,
    Item,
    Payment,
    PaymentApplication,
    Plant,
    PoLine,
    PurchaseOrder,
    Receipt,
    ReplacementReceipt,
    ReplacementRequest,
    Resource,
    ServiceEntry,
    SettlementAgreement,
    SourceChange,
    Supplier,
    TemplateVersion,
    TimeApproval,
    TimeEntry,
    WorkOrder,
)
from app.validation import canonical_json_sha256, quantize_money

D = Decimal


def _parse_date(val: str | None) -> date | None:
    return date.fromisoformat(val) if val is not None else None


def _parse_decimal(val: str | int | Decimal | None) -> Decimal | None:
    return D(str(val)) if val is not None else None


def _append_change(
    session: Session,
    epoch: int,
    resource: str,
    source_id: str,
    operation: str,
    changed_at: datetime,
) -> None:
    session.add(
        SourceChange(
            epoch=epoch,
            resource=resource,
            source_id=source_id,
            operation=operation,
            changed_at=changed_at,
        )
    )


def load_fixture_json(handoff_dir: Path, filename: str) -> Any:
    return json.loads((handoff_dir / "fixtures" / filename).read_text(encoding="utf-8"))


def seed_stage_fixtures(
    session: Session,
    handoff_dir: Path,
    storage_root: Path,
    epoch: int,
    business_time: datetime,
    through_stage: int,
    config_id: str = "CFG-CANONICAL-R1",
) -> dict[str, int]:
    """Load canonical fixture rows and render documents through `through_stage`.

    Must execute inside an active transaction holding the source mutator advisory lock.
    Caller handles rollback and epoch storage cleanup on exception.
    """
    if business_time.tzinfo is None:
        business_time = business_time.replace(tzinfo=timezone.utc)

    source_rows: list[dict[str, Any]] = load_fixture_json(handoff_dir, "source_rows.json")
    recipes: list[dict[str, Any]] = load_fixture_json(handoff_dir, "document_recipes.json")

    stage_rows = [r for r in source_rows if r["stage"] <= through_stage]
    stage_recipes = [r for r in recipes if r["stage"] <= through_stage]

    # Cache loaded templates by template_version_id and template_key
    template_by_key: dict[str, TemplateVersion] = {}
    template_by_id: dict[str, TemplateVersion] = {}

    for entry in stage_rows:
        table = entry["table"]
        v = entry["values"]

        if table == "control.template_versions":
            content_raw = v["content"]
            if isinstance(content_raw, dict) and "read_template_file" in content_raw:
                content = read_template_file(handoff_dir, content_raw["read_template_file"])
            elif isinstance(content_raw, str):
                content = content_raw
            else:
                raise ApiError(500, "INVALID_FIXTURE_TEMPLATE", f"Invalid template content sentinel for {v['id']}")

            existing = session.get(TemplateVersion, v["id"])
            if existing is None:
                tv = TemplateVersion(
                    id=v["id"],
                    template_key=v["template_key"],
                    version=int(v["version"]),
                    content=content,
                    created_at=business_time,
                )
                session.add(tv)
                session.flush()
            else:
                tv = existing
            template_by_key[tv.template_key] = tv
            template_by_id[tv.id] = tv

        elif table == "reference.plants":
            row = Plant(
                id=v["id"],
                code=v["code"],
                name=v["name"],
                city=v["city"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "reference/plants", row.id, "UPSERT", business_time)

        elif table == "erp.suppliers":
            row = Supplier(
                id=v["id"],
                name=v["name"],
                category=v["category"],
                email=v["email"],
                active=bool(v["active"]),
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/suppliers", row.id, "UPSERT", business_time)

        elif table == "reference.items":
            row = Item(
                id=v["id"],
                name=v["name"],
                kind=v["kind"],
                uom=v["uom"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "reference/items", row.id, "UPSERT", business_time)

        elif table == "clm.contracts":
            supplier = session.get(Supplier, v["supplier_id"])
            plant = session.get(Plant, v["plant_id"])
            if supplier is None or plant is None:
                raise ApiError(422, "FK_VIOLATION", f"Contract {v['id']} references missing supplier or plant")
            starts_on = _parse_date(v["starts_on"])
            ends_on = _parse_date(v["ends_on"])
            if starts_on is None or ends_on is None or ends_on <= starts_on:
                raise ApiError(422, "INVALID_DATE_RANGE", f"Contract {v['id']} must satisfy ends_on > starts_on")
            row = Contract(
                id=v["id"],
                supplier_id=v["supplier_id"],
                plant_id=v["plant_id"],
                title=v["title"],
                kind=v["kind"],
                starts_on=starts_on,
                ends_on=ends_on,
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "clm/contracts", row.id, "UPSERT", business_time)

        elif table == "clm.contract_versions":
            contract = session.get(Contract, v["contract_id"])
            if contract is None:
                raise ApiError(422, "FK_VIOLATION", f"Contract version {v['id']} references missing contract")
            eff_from = _parse_date(v["effective_from"])
            eff_to = _parse_date(v["effective_to"])
            executed_on = _parse_date(v["executed_on"])
            if eff_from is None or executed_on is None:
                raise ApiError(422, "INVALID_DATE", f"Contract version {v['id']} missing required dates")
            if eff_to is not None and eff_to <= eff_from:
                raise ApiError(422, "INVALID_DATE_RANGE", f"Contract version {v['id']} invalid effective window")
            row = ContractVersion(
                id=v["id"],
                contract_id=v["contract_id"],
                version_no=int(v["version_no"]),
                executed_on=executed_on,
                effective_from=eff_from,
                effective_to=eff_to,
                predecessor_id=v["predecessor_id"],
                status=v["status"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "clm/contract-versions", row.id, "UPSERT", business_time)

        elif table == "control.contract_facts":
            version = session.get(ContractVersion, v["version_id"])
            tv = template_by_id.get(v["template_version_id"]) or session.get(TemplateVersion, v["template_version_id"])
            if version is None or tv is None:
                raise ApiError(422, "FK_VIOLATION", f"Contract facts {v['version_id']} references missing version/template")
            computed_hash = canonical_json_sha256(v["facts"])
            if computed_hash != v["facts_sha256"]:
                raise ApiError(422, "FACTS_HASH_MISMATCH", f"Contract facts hash mismatch for {v['version_id']}")
            row = ContractFact(
                version_id=v["version_id"],
                template_version_id=v["template_version_id"],
                facts=v["facts"],
                facts_sha256=computed_hash,
            )
            session.add(row)
            session.flush()

        elif table == "erp.purchase_orders":
            supplier = session.get(Supplier, v["supplier_id"])
            plant = session.get(Plant, v["plant_id"])
            cited_version = session.get(ContractVersion, v["cited_version_id"])
            if supplier is None or plant is None or cited_version is None:
                raise ApiError(422, "FK_VIOLATION", f"PO {v['id']} references missing supplier, plant, or contract version")
            contract = session.get(Contract, cited_version.contract_id)
            if contract is None or contract.supplier_id != supplier.id or contract.plant_id != plant.id:
                raise ApiError(422, "PO_CONTEXT_MISMATCH", f"PO {v['id']} supplier/plant mismatch with cited contract")
            if v["currency"] != "INR":
                raise ApiError(422, "UNSUPPORTED_CURRENCY", f"PO {v['id']} currency must be INR")
            row = PurchaseOrder(
                id=v["id"],
                supplier_id=v["supplier_id"],
                plant_id=v["plant_id"],
                cited_version_id=v["cited_version_id"],
                ordered_on=_parse_date(v["ordered_on"]),
                currency=v["currency"],
                status=v["status"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/purchase-orders", row.id, "UPSERT", business_time)

        elif table == "erp.po_lines":
            po = session.get(PurchaseOrder, v["po_id"])
            item = session.get(Item, v["item_id"])
            if po is None or item is None:
                raise ApiError(422, "FK_VIOLATION", f"PO line {v['id']} references missing PO or item")
            if v["uom"] != item.uom:
                raise ApiError(422, "UOM_MISMATCH", f"PO line {v['id']} UOM does not match item {item.id}")
            due_on = _parse_date(v["due_on"])
            if due_on is None or due_on < po.ordered_on:
                raise ApiError(422, "INVALID_DATE", f"PO line {v['id']} due_on precedes PO ordered_on")
            qty = _parse_decimal(v["quantity"])
            unit_price = _parse_decimal(v["unit_price"])
            if qty is None or qty <= 0 or unit_price is None or unit_price < 0:
                raise ApiError(422, "INVALID_QUANTITY", f"PO line {v['id']} invalid quantity or price")
            row = PoLine(
                id=v["id"],
                po_id=v["po_id"],
                line_no=int(v["line_no"]),
                item_id=v["item_id"],
                quantity=qty,
                uom=v["uom"],
                unit_price=unit_price,
                due_on=due_on,
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/po-lines", row.id, "UPSERT", business_time)

        elif table == "erp.receipts":
            po_line = session.get(PoLine, v["po_line_id"])
            if po_line is None:
                raise ApiError(422, "FK_VIOLATION", f"Receipt {v['id']} references missing PO line")
            po = session.get(PurchaseOrder, po_line.po_id)
            item = session.get(Item, po_line.item_id)
            if item is None or item.kind != "GOODS":
                raise ApiError(422, "INVALID_ITEM_KIND", f"Receipt {v['id']} must reference a GOODS item line")
            rec_on = _parse_date(v["received_on"])
            if rec_on is None or po is None or rec_on < po.ordered_on:
                raise ApiError(422, "INVALID_DATE", f"Receipt {v['id']} received_on precedes PO ordered_on")
            qty = _parse_decimal(v["quantity"])
            if qty is None or qty <= 0:
                raise ApiError(422, "INVALID_QUANTITY", f"Receipt {v['id']} quantity must be positive")
            row = Receipt(
                id=v["id"],
                po_line_id=v["po_line_id"],
                received_on=rec_on,
                quantity=qty,
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/receipts", row.id, "UPSERT", business_time)

        elif table == "qms.inspections":
            receipt = session.get(Receipt, v["receipt_id"])
            if receipt is None:
                raise ApiError(422, "FK_VIOLATION", f"Inspection {v['id']} references missing receipt")
            insp_on = _parse_date(v["inspected_on"])
            if insp_on is None or insp_on < receipt.received_on:
                raise ApiError(422, "INVALID_DATE", f"Inspection {v['id']} precedes receipt date")
            insp_qty = _parse_decimal(v["inspected_quantity"])
            acc_qty = _parse_decimal(v["accepted_quantity"])
            rej_qty = _parse_decimal(v["rejected_quantity"])
            if insp_qty != receipt.quantity or acc_qty is None or rej_qty is None or acc_qty + rej_qty != insp_qty:
                raise ApiError(422, "INVALID_QUANTITY", f"Inspection {v['id']} quantities inconsistent with receipt")
            row = Inspection(
                id=v["id"],
                receipt_id=v["receipt_id"],
                inspected_on=insp_on,
                inspected_quantity=insp_qty,
                accepted_quantity=acc_qty,
                rejected_quantity=rej_qty,
                sample_quantity=_parse_decimal(v.get("sample_quantity")),
                reason=v["reason"],
                approved_by=v["approved_by"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "qms/inspections", row.id, "UPSERT", business_time)

        elif table == "qms.replacement_requests":
            inspection = session.get(Inspection, v["inspection_id"])
            if inspection is None:
                raise ApiError(422, "FK_VIOLATION", f"Replacement request {v['id']} references missing inspection")
            notice_on = _parse_date(v["notice_on"])
            due_on = _parse_date(v["due_on"])
            if notice_on is None or due_on is None or due_on < notice_on:
                raise ApiError(422, "INVALID_DATE", f"Replacement request {v['id']} due_on precedes notice_on")
            req_qty = _parse_decimal(v["requested_quantity"])
            if req_qty is None or req_qty <= 0 or req_qty > inspection.rejected_quantity:
                raise ApiError(
                    422,
                    "INVALID_QUANTITY",
                    f"Replacement request {v['id']} requested_quantity exceeds rejected quantity",
                )
            row = ReplacementRequest(
                id=v["id"],
                inspection_id=v["inspection_id"],
                notice_on=notice_on,
                due_on=due_on,
                requested_quantity=req_qty,
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "qms/replacement-requests", row.id, "UPSERT", business_time)

        elif table == "erp.invoices":
            po = session.get(PurchaseOrder, v["po_id"])
            if po is None:
                raise ApiError(422, "FK_VIOLATION", f"Invoice {v['id']} references missing PO")
            if v["currency"] != "INR":
                raise ApiError(422, "UNSUPPORTED_CURRENCY", f"Invoice {v['id']} currency must be INR")
            inv_on = _parse_date(v["invoice_on"])
            rec_on = _parse_date(v["received_on"])
            if inv_on is None or rec_on is None or rec_on < inv_on:
                raise ApiError(422, "INVALID_DATE", f"Invoice {v['id']} received_on precedes invoice_on")
            row = Invoice(
                id=v["id"],
                po_id=v["po_id"],
                invoice_no=v["invoice_no"],
                invoice_on=inv_on,
                received_on=rec_on,
                currency=v["currency"],
                status=v["status"],
                total=quantize_money(v["total"]),
                submission_channel=v["submission_channel"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/invoices", row.id, "UPSERT", business_time)

        elif table == "erp.invoice_lines":
            inv = session.get(Invoice, v["invoice_id"])
            po_line = session.get(PoLine, v["po_line_id"])
            if inv is None or po_line is None:
                raise ApiError(422, "FK_VIOLATION", f"Invoice line {v['id']} references missing invoice or PO line")
            if po_line.po_id != inv.po_id:
                raise ApiError(422, "PO_MISMATCH", f"Invoice line {v['id']} PO line does not belong to invoice PO")
            qty = _parse_decimal(v["quantity"])
            unit_price = _parse_decimal(v["unit_price"])
            if qty is None or qty <= 0 or unit_price is None or unit_price < 0:
                raise ApiError(422, "INVALID_QUANTITY", f"Invoice line {v['id']} invalid quantity or price")
            computed_total = quantize_money(qty * unit_price)
            expected_total = quantize_money(v["line_total"])
            if computed_total != expected_total:
                raise ApiError(
                    422,
                    "INVOICE_MATH_ERROR",
                    f"Invoice line {v['id']} total {expected_total} != rounded qty*price {computed_total}",
                )
            service_entry_id = v.get("service_entry_id")
            if service_entry_id is not None:
                se = session.get(ServiceEntry, service_entry_id)
                if se is None or se.po_line_id != po_line.id:
                    raise ApiError(
                        422,
                        "SERVICE_ENTRY_MISMATCH",
                        f"Invoice line {v['id']} service_entry_id does not match PO line {po_line.id}",
                    )
            row = InvoiceLine(
                id=v["id"],
                invoice_id=v["invoice_id"],
                line_no=int(v["line_no"]),
                po_line_id=v["po_line_id"],
                quantity=qty,
                unit_price=unit_price,
                line_total=computed_total,
                service_entry_id=service_entry_id,
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/invoice-lines", row.id, "UPSERT", business_time)

        elif table == "eam.assets":
            if session.get(Plant, v["plant_id"]) is None:
                raise ApiError(422, "FK_VIOLATION", f"Asset {v['id']} references missing plant")
            row = Asset(
                id=v["id"],
                plant_id=v["plant_id"],
                name=v["name"],
                commissioned_on=_parse_date(v["commissioned_on"]),
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "eam/assets", row.id, "UPSERT", business_time)

        elif table == "eam.work_orders":
            if session.get(Asset, v["asset_id"]) is None or session.get(PoLine, v["po_line_id"]) is None:
                raise ApiError(422, "FK_VIOLATION", f"Work order {v['id']} references missing asset or PO line")
            opened = _parse_date(v["opened_on"])
            closed = _parse_date(v.get("closed_on"))
            if closed is not None and opened is not None and closed < opened:
                raise ApiError(422, "INVALID_DATE", f"Work order {v['id']} closed_on precedes opened_on")
            row = WorkOrder(
                id=v["id"],
                asset_id=v["asset_id"],
                po_line_id=v["po_line_id"],
                opened_on=opened,
                closed_on=closed,
                description=v["description"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "eam/work-orders", row.id, "UPSERT", business_time)

        elif table == "eam.completions":
            if session.get(WorkOrder, v["work_order_id"]) is None:
                raise ApiError(422, "FK_VIOLATION", f"Completion {v['id']} references missing work order")
            row = Completion(
                id=v["id"],
                work_order_id=v["work_order_id"],
                completed_on=_parse_date(v["completed_on"]),
                summary=v["summary"],
                accepted_by=v["accepted_by"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "eam/completions", row.id, "UPSERT", business_time)

        elif table == "wfm.resources":
            if session.get(Supplier, v["supplier_id"]) is None:
                raise ApiError(422, "FK_VIOLATION", f"Resource {v['id']} references missing supplier")
            row = Resource(
                id=v["id"],
                supplier_id=v["supplier_id"],
                name=v["name"],
                role=v["role"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "wfm/resources", row.id, "UPSERT", business_time)

        elif table == "wfm.assignments":
            res = session.get(Resource, v["resource_id"])
            wo = session.get(WorkOrder, v["work_order_id"])
            if res is None or wo is None:
                raise ApiError(422, "FK_VIOLATION", f"Assignment {v['id']} references missing resource or work order")
            po_line = session.get(PoLine, wo.po_line_id)
            po = session.get(PurchaseOrder, po_line.po_id) if po_line else None
            if po is not None and res.supplier_id != po.supplier_id:
                raise ApiError(422, "SUPPLIER_MISMATCH", f"Assignment {v['id']} resource supplier != PO supplier")
            starts = _parse_date(v["starts_on"])
            ends = _parse_date(v["ends_on"])
            if starts is None or ends is None or ends < starts:
                raise ApiError(422, "INVALID_DATE", f"Assignment {v['id']} ends_on precedes starts_on")
            row = Assignment(
                id=v["id"],
                resource_id=v["resource_id"],
                work_order_id=v["work_order_id"],
                starts_on=starts,
                ends_on=ends,
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "wfm/assignments", row.id, "UPSERT", business_time)

        elif table == "wfm.time_entries":
            assign = session.get(Assignment, v["assignment_id"])
            if assign is None:
                raise ApiError(422, "FK_VIOLATION", f"Time entry {v['id']} references missing assignment")
            work_on = _parse_date(v["work_on"])
            if work_on is None or work_on < assign.starts_on or work_on > assign.ends_on:
                raise ApiError(422, "INVALID_DATE", f"Time entry {v['id']} work_on outside assignment window")
            hrs = _parse_decimal(v["hours"])
            if hrs is None or hrs <= 0 or hrs > 24:
                raise ApiError(422, "INVALID_HOURS", f"Time entry {v['id']} hours must be in (0, 24]")
            row = TimeEntry(
                id=v["id"],
                assignment_id=v["assignment_id"],
                work_on=work_on,
                hours=hrs,
                work_kind=v["work_kind"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "wfm/time-entries", row.id, "UPSERT", business_time)

        elif table == "wfm.time_approvals":
            entry = session.get(TimeEntry, v["time_entry_id"])
            if entry is None:
                raise ApiError(422, "FK_VIOLATION", f"Time approval {v['id']} references missing time entry")
            app_hrs = _parse_decimal(v["approved_hours"])
            app_on = _parse_date(v["approved_on"])
            if app_hrs is None or app_hrs < 0 or app_hrs > entry.hours:
                raise ApiError(422, "INVALID_HOURS", f"Time approval {v['id']} exceeds recorded hours")
            if app_on is None or app_on < entry.work_on:
                raise ApiError(422, "INVALID_DATE", f"Time approval {v['id']} precedes work_on")
            row = TimeApproval(
                id=v["id"],
                time_entry_id=v["time_entry_id"],
                approved_hours=app_hrs,
                approved_on=app_on,
                approved_by=v["approved_by"],
                reason=v["reason"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "wfm/time-approvals", row.id, "UPSERT", business_time)

        elif table == "erp.service_entries":
            po_line = session.get(PoLine, v["po_line_id"])
            comp = session.get(Completion, v["completion_id"])
            if po_line is None or comp is None:
                raise ApiError(422, "FK_VIOLATION", f"Service entry {v['id']} references missing PO line or completion")
            acc_hrs = _parse_decimal(v["accepted_hours"])
            if acc_hrs is None or acc_hrs <= 0:
                raise ApiError(422, "INVALID_HOURS", f"Service entry {v['id']} accepted_hours must be positive")
            row = ServiceEntry(
                id=v["id"],
                po_line_id=v["po_line_id"],
                completion_id=v["completion_id"],
                accepted_hours=acc_hrs,
                accepted_on=_parse_date(v["accepted_on"]),
                approved_by=v["approved_by"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/service-entries", row.id, "UPSERT", business_time)

        elif table == "erp.payments":
            if session.get(Supplier, v["supplier_id"]) is None:
                raise ApiError(422, "FK_VIOLATION", f"Payment {v['id']} references missing supplier")
            if v["currency"] != "INR":
                raise ApiError(422, "UNSUPPORTED_CURRENCY", f"Payment {v['id']} must use INR")
            amt = quantize_money(v["amount"])
            if amt <= 0:
                raise ApiError(422, "INVALID_AMOUNT", f"Payment {v['id']} amount must be positive")
            row = Payment(
                id=v["id"],
                supplier_id=v["supplier_id"],
                paid_on=_parse_date(v["paid_on"]),
                currency=v["currency"],
                amount=amt,
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/payments", row.id, "UPSERT", business_time)

        elif table == "erp.payment_applications":
            pay = session.get(Payment, v["payment_id"])
            inv = session.get(Invoice, v["invoice_id"])
            if pay is None or inv is None:
                raise ApiError(422, "FK_VIOLATION", f"Payment application {v['id']} references missing payment/invoice")
            po = session.get(PurchaseOrder, inv.po_id)
            if po is not None and po.supplier_id != pay.supplier_id:
                raise ApiError(422, "SUPPLIER_MISMATCH", f"Payment application {v['id']} supplier mismatch")
            applied_on = _parse_date(v["applied_on"])
            if applied_on is None or applied_on < pay.paid_on or applied_on < inv.invoice_on:
                raise ApiError(422, "INVALID_DATE", f"Payment application {v['id']} date invalid")
            amt = quantize_money(v["amount"])
            if amt <= 0:
                raise ApiError(422, "INVALID_AMOUNT", f"Payment application {v['id']} amount must be positive")
            row = PaymentApplication(
                id=v["id"],
                payment_id=v["payment_id"],
                invoice_id=v["invoice_id"],
                applied_on=applied_on,
                amount=amt,
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/payment-applications", row.id, "UPSERT", business_time)

        elif table == "erp.claims":
            cv = session.get(ContractVersion, v["contract_version_id"])
            sup = session.get(Supplier, v["supplier_id"])
            if cv is None or sup is None:
                raise ApiError(422, "FK_VIOLATION", f"Claim {v['id']} references missing contract version or supplier")
            contract = session.get(Contract, cv.contract_id)
            if contract is not None and contract.supplier_id != sup.id:
                raise ApiError(422, "SUPPLIER_MISMATCH", f"Claim {v['id']} supplier does not match contract")
            p_from = _parse_date(v["period_from"])
            p_to = _parse_date(v["period_to"])
            if p_from is None or p_to is None or p_to <= p_from:
                raise ApiError(422, "INVALID_DATE_RANGE", f"Claim {v['id']} invalid period")
            claimed = quantize_money(v["claimed_amount"])
            approved = quantize_money(v["approved_amount"]) if v.get("approved_amount") is not None else None
            if approved is not None and (approved < 0 or approved > claimed):
                raise ApiError(422, "INVALID_AMOUNT", f"Claim {v['id']} approved_amount exceeds claimed_amount")
            row = Claim(
                id=v["id"],
                contract_version_id=v["contract_version_id"],
                supplier_id=v["supplier_id"],
                claim_kind=v["claim_kind"],
                period_from=p_from,
                period_to=p_to,
                opened_on=_parse_date(v["opened_on"]),
                claimed_amount=claimed,
                approved_amount=approved,
                status=v["status"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/claims", row.id, "UPSERT", business_time)

        elif table == "erp.settlement_agreements":
            claim = session.get(Claim, v["claim_id"])
            if claim is None:
                raise ApiError(422, "FK_VIOLATION", f"Settlement {v['id']} references missing claim")
            amt = quantize_money(v["agreed_amount"])
            if claim.approved_amount is None or amt <= 0 or amt > claim.approved_amount:
                raise ApiError(422, "INVALID_AMOUNT", f"Settlement {v['id']} exceeds claim approved_amount")
            row = SettlementAgreement(
                id=v["id"],
                claim_id=v["claim_id"],
                agreed_on=_parse_date(v["agreed_on"]),
                agreed_amount=amt,
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/settlement-agreements", row.id, "UPSERT", business_time)

        elif table == "erp.credit_notes":
            sup = session.get(Supplier, v["supplier_id"])
            if sup is None:
                raise ApiError(422, "FK_VIOLATION", f"Credit note {v['id']} references missing supplier")
            settlement_id = v.get("settlement_id")
            if settlement_id is not None and session.get(SettlementAgreement, settlement_id) is None:
                raise ApiError(422, "FK_VIOLATION", f"Credit note {v['id']} references missing settlement")
            amt = quantize_money(v["amount"])
            row = CreditNote(
                id=v["id"],
                supplier_id=v["supplier_id"],
                settlement_id=settlement_id,
                issued_on=_parse_date(v["issued_on"]),
                currency=v["currency"],
                amount=amt,
                reason=v["reason"],
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/credit-notes", row.id, "UPSERT", business_time)

        elif table == "erp.credit_applications":
            credit = session.get(CreditNote, v["credit_id"])
            inv = session.get(Invoice, v["invoice_id"])
            if credit is None or inv is None:
                raise ApiError(422, "FK_VIOLATION", f"Credit application {v['id']} references missing credit or invoice")
            po = session.get(PurchaseOrder, inv.po_id)
            if po is not None and po.supplier_id != credit.supplier_id:
                raise ApiError(422, "SUPPLIER_MISMATCH", f"Credit application {v['id']} supplier mismatch")
            applied_on = _parse_date(v["applied_on"])
            if applied_on is None or applied_on < credit.issued_on:
                raise ApiError(422, "INVALID_DATE", f"Credit application {v['id']} precedes credit issue date")
            amt = quantize_money(v["amount"])
            row = CreditApplication(
                id=v["id"],
                credit_id=v["credit_id"],
                invoice_id=v["invoice_id"],
                applied_on=applied_on,
                amount=amt,
                updated_at=business_time,
            )
            session.add(row)
            session.flush()
            _append_change(session, epoch, "erp/credit-applications", row.id, "UPSERT", business_time)

        else:
            raise ApiError(
                500,
                "UNSUPPORTED_FIXTURE_TABLE",
                f"Table '{table}' is not supported in Stage 04 fixture loader",
            )

    # Render documents strictly from persisted template versions + validated recipes
    for recipe in stage_recipes:
        tpl_key = recipe["template_key"]
        tv = template_by_key.get(tpl_key)
        if tv is None:
            tv = session.scalar(
                select(TemplateVersion)
                .where(TemplateVersion.template_key == tpl_key)
                .order_by(TemplateVersion.version.desc())
            )
        if tv is None:
            raise ApiError(422, "TEMPLATE_NOT_FOUND", f"No template version persisted for key '{tpl_key}'")

        # Ensure contract document params match authoritative private contract_facts
        for tgt in recipe["targets"]:
            if tgt["target_kind"] == "CONTRACT_VERSION":
                fact_row = session.get(ContractFact, tgt["target_id"])
                if fact_row is None:
                    raise ApiError(422, "MISSING_CONTRACT_FACTS", f"Missing contract facts for {tgt['target_id']}")
                for fk, fv in fact_row.facts.items():
                    if str(recipe["params"].get(fk)) != str(fv):
                        raise ApiError(
                            422,
                            "DOC_FACT_MISMATCH",
                            f"Document {recipe['id']} param '{fk}' differs from persisted contract facts",
                        )

        allowed_fields = set(extract_placeholders(tv.content))
        render_params = {
            k: v
            for k, v in recipe["params"].items()
            if k in allowed_fields or k != "title"
        }
        rendered_text = substitute_template(tv.content, render_params)
        pdf_bytes = render_pdf(rendered_text, title=recipe["title"])
        rel_path, sha256_hex, size_bytes = write_document_atomic(
            storage_root=storage_root,
            epoch=epoch,
            doc_id=recipe["id"],
            extension="pdf",
            data=pdf_bytes,
        )

        doc_row = Document(
            id=recipe["id"],
            logical_key=recipe["logical_key"],
            version_no=int(recipe["version_no"]),
            document_type=tpl_key.upper(),
            title=recipe["title"],
            media_type="application/pdf",
            relative_path=rel_path,
            sha256=sha256_hex,
            size_bytes=size_bytes,
            issued_on=_parse_date(recipe["issued_on"]),
            updated_at=business_time,
        )
        session.add(doc_row)
        session.flush()
        _append_change(session, epoch, "dms/documents", doc_row.id, "UPSERT", business_time)

        for tgt in recipe["targets"]:
            link_row = DocumentLink(
                document_id=doc_row.id,
                target_kind=tgt["target_kind"],
                target_id=tgt["target_id"],
                updated_at=business_time,
            )
            session.add(link_row)
            session.flush()
            _append_change(
                session,
                epoch,
                "dms/document-links",
                f"{link_row.document_id}:{link_row.target_kind}:{link_row.target_id}",
                "UPSERT",
                business_time,
            )

    # Schedule controlled business events for requested stage (all start PENDING)
    if through_stage >= 2:
        event_defs: list[dict[str, Any]] = load_fixture_json(handoff_dir, "events.json")
        for ev in event_defs:
            if int(ev["stage"]) > through_stage:
                continue
            due_dt = datetime.fromisoformat(ev["due_at"].replace("Z", "+00:00")).astimezone(timezone.utc)
            ev_id = f"EVT-E{epoch}-{ev['key']}"
            session.add(
                Event(
                    id=ev_id,
                    run_id=f"RUN-E{epoch:04d}",
                    event_key=ev["key"],
                    event_type=ev["event_type"],
                    due_at=due_dt,
                    config_id=config_id,
                    payload=ev["payload"],
                    status="PENDING",
                    attempts=0,
                    created_at=business_time,
                )
            )
        session.flush()

    return collect_source_counts(session)


def collect_source_counts(session: Session) -> dict[str, int]:
    """Return authoritative row counts for all Stage 01/02 source resources."""
    from sqlalchemy import func

    model_map = {
        "reference.plants": Plant,
        "reference.items": Item,
        "erp.suppliers": Supplier,
        "clm.contracts": Contract,
        "clm.contract_versions": ContractVersion,
        "erp.purchase_orders": PurchaseOrder,
        "erp.po_lines": PoLine,
        "erp.receipts": Receipt,
        "qms.inspections": Inspection,
        "qms.replacement_requests": ReplacementRequest,
        "qms.replacement_receipts": ReplacementReceipt,
        "erp.invoices": Invoice,
        "erp.invoice_lines": InvoiceLine,
        "eam.assets": Asset,
        "eam.work_orders": WorkOrder,
        "eam.completions": Completion,
        "wfm.resources": Resource,
        "wfm.assignments": Assignment,
        "wfm.time_entries": TimeEntry,
        "wfm.time_approvals": TimeApproval,
        "erp.service_entries": ServiceEntry,
        "erp.payments": Payment,
        "erp.payment_applications": PaymentApplication,
        "erp.claims": Claim,
        "erp.settlement_agreements": SettlementAgreement,
        "erp.credit_notes": CreditNote,
        "erp.credit_applications": CreditApplication,
        "dms.documents": Document,
        "dms.document_links": DocumentLink,
        "dms.emails": Email,
        "dms.email_attachments": EmailAttachment,
    }
    return {
        label: int(session.scalar(select(func.count()).select_from(model)) or 0)
        for label, model in model_map.items()
    }
