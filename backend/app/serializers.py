"""Canonical JSON serialization helpers for read-only source DTOs."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from app.models import (
    Asset,
    Assignment,
    Claim,
    Completion,
    Contract,
    ContractVersion,
    CreditApplication,
    CreditNote,
    Document,
    DocumentLink,
    Email,
    EmailAttachment,
    Inspection,
    Invoice,
    InvoiceHold,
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
    Supplier,
    TimeApproval,
    TimeEntry,
    WorkOrder,
)


def fmt_dt(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def fmt_date(d: date | None) -> str | None:
    return d.isoformat() if d is not None else None


def fmt_decimal(v: Decimal | None) -> str | None:
    if v is None:
        return None
    return format(v, "f")


def serialize_plant(row: Plant) -> dict[str, Any]:
    return {
        "id": row.id,
        "code": row.code,
        "name": row.name,
        "city": row.city,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_item(row: Item) -> dict[str, Any]:
    return {
        "id": row.id,
        "name": row.name,
        "kind": row.kind,
        "uom": row.uom,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_supplier(row: Supplier) -> dict[str, Any]:
    return {
        "id": row.id,
        "name": row.name,
        "category": row.category,
        "email": row.email,
        "active": row.active,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_contract(row: Contract) -> dict[str, Any]:
    return {
        "id": row.id,
        "supplier_id": row.supplier_id,
        "plant_id": row.plant_id,
        "title": row.title,
        "kind": row.kind,
        "starts_on": fmt_date(row.starts_on),
        "ends_on": fmt_date(row.ends_on),
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_contract_version(row: ContractVersion) -> dict[str, Any]:
    return {
        "id": row.id,
        "contract_id": row.contract_id,
        "version_no": row.version_no,
        "executed_on": fmt_date(row.executed_on),
        "effective_from": fmt_date(row.effective_from),
        "effective_to": fmt_date(row.effective_to),
        "predecessor_id": row.predecessor_id,
        "status": row.status,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_po(row: PurchaseOrder) -> dict[str, Any]:
    return {
        "id": row.id,
        "supplier_id": row.supplier_id,
        "plant_id": row.plant_id,
        "cited_version_id": row.cited_version_id,
        "ordered_on": fmt_date(row.ordered_on),
        "currency": row.currency,
        "status": row.status,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_po_line(row: PoLine) -> dict[str, Any]:
    return {
        "id": row.id,
        "po_id": row.po_id,
        "line_no": row.line_no,
        "item_id": row.item_id,
        "quantity": fmt_decimal(row.quantity),
        "uom": row.uom,
        "unit_price": fmt_decimal(row.unit_price),
        "due_on": fmt_date(row.due_on),
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_receipt(row: Receipt) -> dict[str, Any]:
    return {
        "id": row.id,
        "po_line_id": row.po_line_id,
        "received_on": fmt_date(row.received_on),
        "quantity": fmt_decimal(row.quantity),
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_inspection(row: Inspection) -> dict[str, Any]:
    return {
        "id": row.id,
        "receipt_id": row.receipt_id,
        "inspected_on": fmt_date(row.inspected_on),
        "inspected_quantity": fmt_decimal(row.inspected_quantity),
        "accepted_quantity": fmt_decimal(row.accepted_quantity),
        "rejected_quantity": fmt_decimal(row.rejected_quantity),
        "sample_quantity": fmt_decimal(row.sample_quantity),
        "reason": row.reason,
        "approved_by": row.approved_by,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_replacement_request(row: ReplacementRequest) -> dict[str, Any]:
    return {
        "id": row.id,
        "inspection_id": row.inspection_id,
        "notice_on": fmt_date(row.notice_on),
        "due_on": fmt_date(row.due_on),
        "requested_quantity": fmt_decimal(row.requested_quantity),
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_replacement_receipt(row: ReplacementReceipt) -> dict[str, Any]:
    return {
        "id": f"{row.request_id}:{row.receipt_id}",
        "request_id": row.request_id,
        "receipt_id": row.receipt_id,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_invoice(row: Invoice) -> dict[str, Any]:
    return {
        "id": row.id,
        "po_id": row.po_id,
        "invoice_no": row.invoice_no,
        "invoice_on": fmt_date(row.invoice_on),
        "received_on": fmt_date(row.received_on),
        "currency": row.currency,
        "status": row.status,
        "total": fmt_decimal(row.total),
        "submission_channel": row.submission_channel,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_invoice_line(row: InvoiceLine) -> dict[str, Any]:
    return {
        "id": row.id,
        "invoice_id": row.invoice_id,
        "line_no": row.line_no,
        "po_line_id": row.po_line_id,
        "quantity": fmt_decimal(row.quantity),
        "unit_price": fmt_decimal(row.unit_price),
        "line_total": fmt_decimal(row.line_total),
        "service_entry_id": row.service_entry_id,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_invoice_hold(row: InvoiceHold) -> dict[str, Any]:
    return {
        "id": row.id,
        "invoice_id": row.invoice_id,
        "amount": fmt_decimal(row.amount),
        "reason": row.reason,
        "placed_on": fmt_date(row.placed_on),
        "released_on": fmt_date(row.released_on),
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_payment(row: Payment) -> dict[str, Any]:
    return {
        "id": row.id,
        "supplier_id": row.supplier_id,
        "paid_on": fmt_date(row.paid_on),
        "currency": row.currency,
        "amount": fmt_decimal(row.amount),
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_payment_application(row: PaymentApplication) -> dict[str, Any]:
    return {
        "id": row.id,
        "payment_id": row.payment_id,
        "invoice_id": row.invoice_id,
        "applied_on": fmt_date(row.applied_on),
        "amount": fmt_decimal(row.amount),
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_document(row: Document) -> dict[str, Any]:
    return {
        "id": row.id,
        "logical_key": row.logical_key,
        "version_no": row.version_no,
        "document_type": row.document_type,
        "title": row.title,
        "media_type": row.media_type,
        "relative_path": row.relative_path,
        "sha256": row.sha256,
        "size_bytes": row.size_bytes,
        "issued_on": fmt_date(row.issued_on),
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_document_link(row: DocumentLink) -> dict[str, Any]:
    return {
        "id": f"{row.document_id}:{row.target_kind}:{row.target_id}",
        "document_id": row.document_id,
        "target_kind": row.target_kind,
        "target_id": row.target_id,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_email(row: Email) -> dict[str, Any]:
    return {
        "id": row.id,
        "document_id": row.document_id,
        "sender": row.sender,
        "recipient": row.recipient,
        "subject": row.subject,
        "sent_at": fmt_dt(row.sent_at),
        "source_event_id": row.source_event_id,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_email_attachment(row: EmailAttachment) -> dict[str, Any]:
    return {
        "id": f"{row.email_id}:{row.document_id}",
        "email_id": row.email_id,
        "document_id": row.document_id,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_asset(row: Asset) -> dict[str, Any]:
    return {
        "id": row.id,
        "plant_id": row.plant_id,
        "name": row.name,
        "commissioned_on": fmt_date(row.commissioned_on),
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_work_order(row: WorkOrder) -> dict[str, Any]:
    return {
        "id": row.id,
        "asset_id": row.asset_id,
        "po_line_id": row.po_line_id,
        "opened_on": fmt_date(row.opened_on),
        "closed_on": fmt_date(row.closed_on),
        "description": row.description,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_completion(row: Completion) -> dict[str, Any]:
    return {
        "id": row.id,
        "work_order_id": row.work_order_id,
        "completed_on": fmt_date(row.completed_on),
        "summary": row.summary,
        "accepted_by": row.accepted_by,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_resource(row: Resource) -> dict[str, Any]:
    return {
        "id": row.id,
        "supplier_id": row.supplier_id,
        "name": row.name,
        "role": row.role,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_assignment(row: Assignment) -> dict[str, Any]:
    return {
        "id": row.id,
        "resource_id": row.resource_id,
        "work_order_id": row.work_order_id,
        "starts_on": fmt_date(row.starts_on),
        "ends_on": fmt_date(row.ends_on),
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_time_entry(row: TimeEntry) -> dict[str, Any]:
    return {
        "id": row.id,
        "assignment_id": row.assignment_id,
        "work_on": fmt_date(row.work_on),
        "hours": fmt_decimal(row.hours),
        "work_kind": row.work_kind,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_time_approval(row: TimeApproval) -> dict[str, Any]:
    return {
        "id": row.id,
        "time_entry_id": row.time_entry_id,
        "approved_hours": fmt_decimal(row.approved_hours),
        "approved_on": fmt_date(row.approved_on),
        "approved_by": row.approved_by,
        "reason": row.reason,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_service_entry(row: ServiceEntry) -> dict[str, Any]:
    return {
        "id": row.id,
        "po_line_id": row.po_line_id,
        "completion_id": row.completion_id,
        "accepted_hours": fmt_decimal(row.accepted_hours),
        "accepted_on": fmt_date(row.accepted_on),
        "approved_by": row.approved_by,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_claim(row: Claim) -> dict[str, Any]:
    return {
        "id": row.id,
        "contract_version_id": row.contract_version_id,
        "supplier_id": row.supplier_id,
        "claim_kind": row.claim_kind,
        "period_from": fmt_date(row.period_from),
        "period_to": fmt_date(row.period_to),
        "opened_on": fmt_date(row.opened_on),
        "claimed_amount": fmt_decimal(row.claimed_amount),
        "approved_amount": fmt_decimal(row.approved_amount),
        "status": row.status,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_settlement_agreement(row: SettlementAgreement) -> dict[str, Any]:
    return {
        "id": row.id,
        "claim_id": row.claim_id,
        "agreed_on": fmt_date(row.agreed_on),
        "agreed_amount": fmt_decimal(row.agreed_amount),
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_credit_note(row: CreditNote) -> dict[str, Any]:
    return {
        "id": row.id,
        "supplier_id": row.supplier_id,
        "settlement_id": row.settlement_id,
        "issued_on": fmt_date(row.issued_on),
        "currency": row.currency,
        "amount": fmt_decimal(row.amount),
        "reason": row.reason,
        "updated_at": fmt_dt(row.updated_at),
    }


def serialize_credit_application(row: CreditApplication) -> dict[str, Any]:
    return {
        "id": row.id,
        "credit_id": row.credit_id,
        "invoice_id": row.invoice_id,
        "applied_on": fmt_date(row.applied_on),
        "amount": fmt_decimal(row.amount),
        "updated_at": fmt_dt(row.updated_at),
    }
