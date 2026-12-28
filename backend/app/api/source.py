"""Read-only enterprise source-system APIs under /api/v1/.

Fixed route-to-model registry only. Never exposes control/private tables or oracle data.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy import Select, and_, func, select
from sqlalchemy.orm import Session

from app.documents import read_and_verify_document
from app.errors import ApiError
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
    Run,
    ServiceEntry,
    SettlementAgreement,
    SourceChange,
    Supplier,
    TimeApproval,
    TimeEntry,
    WorkOrder,
)
from app.security import require_source_or_admin_read
from app.serializers import (
    fmt_dt,
    serialize_asset,
    serialize_assignment,
    serialize_claim,
    serialize_completion,
    serialize_contract,
    serialize_contract_version,
    serialize_credit_application,
    serialize_credit_note,
    serialize_document,
    serialize_document_link,
    serialize_email,
    serialize_email_attachment,
    serialize_inspection,
    serialize_invoice,
    serialize_invoice_hold,
    serialize_invoice_line,
    serialize_item,
    serialize_payment,
    serialize_payment_application,
    serialize_plant,
    serialize_po,
    serialize_po_line,
    serialize_receipt,
    serialize_replacement_receipt,
    serialize_replacement_request,
    serialize_resource,
    serialize_service_entry,
    serialize_settlement_agreement,
    serialize_supplier,
    serialize_time_approval,
    serialize_time_entry,
    serialize_work_order,
)
from app.services import get_current_run, get_latest_epoch

router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_source_or_admin_read)])

ALLOWED_QUERY_PARAMS = frozenset(
    {"limit", "offset", "supplier_id", "plant_id", "from_date", "to_date", "updated_since"}
)


@dataclass(frozen=True)
class ResourceSpec:
    prefix: str
    resource: str
    model: Any
    serializer: Callable[[Any], dict[str, Any]]
    order_by: tuple[Any, ...]
    date_column: Any | None = None
    supplier_filter: Callable[[Select[Any], str], Select[Any]] | None = None
    plant_filter: Callable[[Select[Any], str], Select[Any]] | None = None
    composite_parser: Callable[[str], dict[str, str] | None] | None = None


def _parse_doc_link_id(raw_id: str) -> dict[str, str] | None:
    parts = raw_id.split(":", 2)
    if len(parts) != 3 or not all(parts):
        return None
    return {"document_id": parts[0], "target_kind": parts[1], "target_id": parts[2]}


def _parse_pair_id(key1: str, key2: str) -> Callable[[str], dict[str, str] | None]:
    def _parse(raw_id: str) -> dict[str, str] | None:
        parts = raw_id.split(":", 1)
        if len(parts) != 2 or not all(parts):
            return None
        return {key1: parts[0], key2: parts[1]}

    return _parse


RESOURCE_REGISTRY: dict[tuple[str, str], ResourceSpec] = {
    ("reference", "plants"): ResourceSpec(
        prefix="reference",
        resource="plants",
        model=Plant,
        serializer=serialize_plant,
        order_by=(Plant.id.asc(),),
        plant_filter=lambda stmt, pid: stmt.where(Plant.id == pid),
    ),
    ("reference", "items"): ResourceSpec(
        prefix="reference",
        resource="items",
        model=Item,
        serializer=serialize_item,
        order_by=(Item.id.asc(),),
    ),
    ("erp", "suppliers"): ResourceSpec(
        prefix="erp",
        resource="suppliers",
        model=Supplier,
        serializer=serialize_supplier,
        order_by=(Supplier.id.asc(),),
        supplier_filter=lambda stmt, sid: stmt.where(Supplier.id == sid),
    ),
    ("clm", "contracts"): ResourceSpec(
        prefix="clm",
        resource="contracts",
        model=Contract,
        serializer=serialize_contract,
        order_by=(Contract.id.asc(),),
        date_column=Contract.starts_on,
        supplier_filter=lambda stmt, sid: stmt.where(Contract.supplier_id == sid),
        plant_filter=lambda stmt, pid: stmt.where(Contract.plant_id == pid),
    ),
    ("clm", "contract-versions"): ResourceSpec(
        prefix="clm",
        resource="contract-versions",
        model=ContractVersion,
        serializer=serialize_contract_version,
        order_by=(ContractVersion.id.asc(),),
        date_column=ContractVersion.effective_from,
        supplier_filter=lambda stmt, sid: stmt.join(Contract, Contract.id == ContractVersion.contract_id).where(
            Contract.supplier_id == sid
        ),
        plant_filter=lambda stmt, pid: stmt.join(Contract, Contract.id == ContractVersion.contract_id).where(
            Contract.plant_id == pid
        ),
    ),
    ("erp", "purchase-orders"): ResourceSpec(
        prefix="erp",
        resource="purchase-orders",
        model=PurchaseOrder,
        serializer=serialize_po,
        order_by=(PurchaseOrder.id.asc(),),
        date_column=PurchaseOrder.ordered_on,
        supplier_filter=lambda stmt, sid: stmt.where(PurchaseOrder.supplier_id == sid),
        plant_filter=lambda stmt, pid: stmt.where(PurchaseOrder.plant_id == pid),
    ),
    ("erp", "po-lines"): ResourceSpec(
        prefix="erp",
        resource="po-lines",
        model=PoLine,
        serializer=serialize_po_line,
        order_by=(PoLine.id.asc(),),
        date_column=PoLine.due_on,
        supplier_filter=lambda stmt, sid: stmt.join(PurchaseOrder, PurchaseOrder.id == PoLine.po_id).where(
            PurchaseOrder.supplier_id == sid
        ),
        plant_filter=lambda stmt, pid: stmt.join(PurchaseOrder, PurchaseOrder.id == PoLine.po_id).where(
            PurchaseOrder.plant_id == pid
        ),
    ),
    ("erp", "receipts"): ResourceSpec(
        prefix="erp",
        resource="receipts",
        model=Receipt,
        serializer=serialize_receipt,
        order_by=(Receipt.id.asc(),),
        date_column=Receipt.received_on,
        supplier_filter=lambda stmt, sid: stmt.join(PoLine, PoLine.id == Receipt.po_line_id)
        .join(PurchaseOrder, PurchaseOrder.id == PoLine.po_id)
        .where(PurchaseOrder.supplier_id == sid),
        plant_filter=lambda stmt, pid: stmt.join(PoLine, PoLine.id == Receipt.po_line_id)
        .join(PurchaseOrder, PurchaseOrder.id == PoLine.po_id)
        .where(PurchaseOrder.plant_id == pid),
    ),
    ("qms", "inspections"): ResourceSpec(
        prefix="qms",
        resource="inspections",
        model=Inspection,
        serializer=serialize_inspection,
        order_by=(Inspection.id.asc(),),
        date_column=Inspection.inspected_on,
        supplier_filter=lambda stmt, sid: stmt.join(Receipt, Receipt.id == Inspection.receipt_id)
        .join(PoLine, PoLine.id == Receipt.po_line_id)
        .join(PurchaseOrder, PurchaseOrder.id == PoLine.po_id)
        .where(PurchaseOrder.supplier_id == sid),
        plant_filter=lambda stmt, pid: stmt.join(Receipt, Receipt.id == Inspection.receipt_id)
        .join(PoLine, PoLine.id == Receipt.po_line_id)
        .join(PurchaseOrder, PurchaseOrder.id == PoLine.po_id)
        .where(PurchaseOrder.plant_id == pid),
    ),
    ("qms", "replacement-requests"): ResourceSpec(
        prefix="qms",
        resource="replacement-requests",
        model=ReplacementRequest,
        serializer=serialize_replacement_request,
        order_by=(ReplacementRequest.id.asc(),),
        date_column=ReplacementRequest.notice_on,
        supplier_filter=lambda stmt, sid: stmt.join(Inspection, Inspection.id == ReplacementRequest.inspection_id)
        .join(Receipt, Receipt.id == Inspection.receipt_id)
        .join(PoLine, PoLine.id == Receipt.po_line_id)
        .join(PurchaseOrder, PurchaseOrder.id == PoLine.po_id)
        .where(PurchaseOrder.supplier_id == sid),
    ),
    ("qms", "replacement-receipts"): ResourceSpec(
        prefix="qms",
        resource="replacement-receipts",
        model=ReplacementReceipt,
        serializer=serialize_replacement_receipt,
        order_by=(ReplacementReceipt.request_id.asc(), ReplacementReceipt.receipt_id.asc()),
        composite_parser=_parse_pair_id("request_id", "receipt_id"),
    ),
    ("erp", "invoices"): ResourceSpec(
        prefix="erp",
        resource="invoices",
        model=Invoice,
        serializer=serialize_invoice,
        order_by=(Invoice.id.asc(),),
        date_column=Invoice.invoice_on,
        supplier_filter=lambda stmt, sid: stmt.join(PurchaseOrder, PurchaseOrder.id == Invoice.po_id).where(
            PurchaseOrder.supplier_id == sid
        ),
        plant_filter=lambda stmt, pid: stmt.join(PurchaseOrder, PurchaseOrder.id == Invoice.po_id).where(
            PurchaseOrder.plant_id == pid
        ),
    ),
    ("erp", "invoice-lines"): ResourceSpec(
        prefix="erp",
        resource="invoice-lines",
        model=InvoiceLine,
        serializer=serialize_invoice_line,
        order_by=(InvoiceLine.id.asc(),),
        supplier_filter=lambda stmt, sid: stmt.join(Invoice, Invoice.id == InvoiceLine.invoice_id)
        .join(PurchaseOrder, PurchaseOrder.id == Invoice.po_id)
        .where(PurchaseOrder.supplier_id == sid),
    ),
    ("erp", "invoice-holds"): ResourceSpec(
        prefix="erp",
        resource="invoice-holds",
        model=InvoiceHold,
        serializer=serialize_invoice_hold,
        order_by=(InvoiceHold.id.asc(),),
        date_column=InvoiceHold.placed_on,
        supplier_filter=lambda stmt, sid: stmt.join(Invoice, Invoice.id == InvoiceHold.invoice_id)
        .join(PurchaseOrder, PurchaseOrder.id == Invoice.po_id)
        .where(PurchaseOrder.supplier_id == sid),
    ),
    ("erp", "payments"): ResourceSpec(
        prefix="erp",
        resource="payments",
        model=Payment,
        serializer=serialize_payment,
        order_by=(Payment.id.asc(),),
        date_column=Payment.paid_on,
        supplier_filter=lambda stmt, sid: stmt.where(Payment.supplier_id == sid),
    ),
    ("erp", "payment-applications"): ResourceSpec(
        prefix="erp",
        resource="payment-applications",
        model=PaymentApplication,
        serializer=serialize_payment_application,
        order_by=(PaymentApplication.id.asc(),),
        date_column=PaymentApplication.applied_on,
        supplier_filter=lambda stmt, sid: stmt.join(Payment, Payment.id == PaymentApplication.payment_id).where(
            Payment.supplier_id == sid
        ),
    ),
    ("dms", "documents"): ResourceSpec(
        prefix="dms",
        resource="documents",
        model=Document,
        serializer=serialize_document,
        order_by=(Document.id.asc(),),
        date_column=Document.issued_on,
    ),
    ("dms", "document-links"): ResourceSpec(
        prefix="dms",
        resource="document-links",
        model=DocumentLink,
        serializer=serialize_document_link,
        order_by=(
            DocumentLink.document_id.asc(),
            DocumentLink.target_kind.asc(),
            DocumentLink.target_id.asc(),
        ),
        composite_parser=_parse_doc_link_id,
    ),
    ("dms", "emails"): ResourceSpec(
        prefix="dms",
        resource="emails",
        model=Email,
        serializer=serialize_email,
        order_by=(Email.id.asc(),),
    ),
    ("dms", "email-attachments"): ResourceSpec(
        prefix="dms",
        resource="email-attachments",
        model=EmailAttachment,
        serializer=serialize_email_attachment,
        order_by=(EmailAttachment.email_id.asc(), EmailAttachment.document_id.asc()),
        composite_parser=_parse_pair_id("email_id", "document_id"),
    ),
    ("eam", "assets"): ResourceSpec(
        prefix="eam",
        resource="assets",
        model=Asset,
        serializer=serialize_asset,
        order_by=(Asset.id.asc(),),
        plant_filter=lambda stmt, pid: stmt.where(Asset.plant_id == pid),
    ),
    ("eam", "work-orders"): ResourceSpec(
        prefix="eam",
        resource="work-orders",
        model=WorkOrder,
        serializer=serialize_work_order,
        order_by=(WorkOrder.id.asc(),),
        date_column=WorkOrder.opened_on,
        supplier_filter=lambda stmt, sid: stmt.join(PoLine, PoLine.id == WorkOrder.po_line_id)
        .join(PurchaseOrder, PurchaseOrder.id == PoLine.po_id)
        .where(PurchaseOrder.supplier_id == sid),
        plant_filter=lambda stmt, pid: stmt.join(Asset, Asset.id == WorkOrder.asset_id).where(
            Asset.plant_id == pid
        ),
    ),
    ("eam", "completions"): ResourceSpec(
        prefix="eam",
        resource="completions",
        model=Completion,
        serializer=serialize_completion,
        order_by=(Completion.id.asc(),),
        date_column=Completion.completed_on,
    ),
    ("wfm", "resources"): ResourceSpec(
        prefix="wfm",
        resource="resources",
        model=Resource,
        serializer=serialize_resource,
        order_by=(Resource.id.asc(),),
        supplier_filter=lambda stmt, sid: stmt.where(Resource.supplier_id == sid),
    ),
    ("wfm", "assignments"): ResourceSpec(
        prefix="wfm",
        resource="assignments",
        model=Assignment,
        serializer=serialize_assignment,
        order_by=(Assignment.id.asc(),),
        date_column=Assignment.starts_on,
        supplier_filter=lambda stmt, sid: stmt.join(Resource, Resource.id == Assignment.resource_id).where(
            Resource.supplier_id == sid
        ),
    ),
    ("wfm", "time-entries"): ResourceSpec(
        prefix="wfm",
        resource="time-entries",
        model=TimeEntry,
        serializer=serialize_time_entry,
        order_by=(TimeEntry.id.asc(),),
        date_column=TimeEntry.work_on,
        supplier_filter=lambda stmt, sid: stmt.join(Assignment, Assignment.id == TimeEntry.assignment_id)
        .join(Resource, Resource.id == Assignment.resource_id)
        .where(Resource.supplier_id == sid),
    ),
    ("wfm", "time-approvals"): ResourceSpec(
        prefix="wfm",
        resource="time-approvals",
        model=TimeApproval,
        serializer=serialize_time_approval,
        order_by=(TimeApproval.id.asc(),),
        date_column=TimeApproval.approved_on,
        supplier_filter=lambda stmt, sid: stmt.join(TimeEntry, TimeEntry.id == TimeApproval.time_entry_id)
        .join(Assignment, Assignment.id == TimeEntry.assignment_id)
        .join(Resource, Resource.id == Assignment.resource_id)
        .where(Resource.supplier_id == sid),
    ),
    ("erp", "service-entries"): ResourceSpec(
        prefix="erp",
        resource="service-entries",
        model=ServiceEntry,
        serializer=serialize_service_entry,
        order_by=(ServiceEntry.id.asc(),),
        date_column=ServiceEntry.accepted_on,
        supplier_filter=lambda stmt, sid: stmt.join(PoLine, PoLine.id == ServiceEntry.po_line_id)
        .join(PurchaseOrder, PurchaseOrder.id == PoLine.po_id)
        .where(PurchaseOrder.supplier_id == sid),
    ),
    ("erp", "claims"): ResourceSpec(
        prefix="erp",
        resource="claims",
        model=Claim,
        serializer=serialize_claim,
        order_by=(Claim.id.asc(),),
        date_column=Claim.opened_on,
        supplier_filter=lambda stmt, sid: stmt.where(Claim.supplier_id == sid),
    ),
    ("erp", "settlement-agreements"): ResourceSpec(
        prefix="erp",
        resource="settlement-agreements",
        model=SettlementAgreement,
        serializer=serialize_settlement_agreement,
        order_by=(SettlementAgreement.id.asc(),),
        date_column=SettlementAgreement.agreed_on,
        supplier_filter=lambda stmt, sid: stmt.join(Claim, Claim.id == SettlementAgreement.claim_id).where(
            Claim.supplier_id == sid
        ),
    ),
    ("erp", "credit-notes"): ResourceSpec(
        prefix="erp",
        resource="credit-notes",
        model=CreditNote,
        serializer=serialize_credit_note,
        order_by=(CreditNote.id.asc(),),
        date_column=CreditNote.issued_on,
        supplier_filter=lambda stmt, sid: stmt.where(CreditNote.supplier_id == sid),
    ),
    ("erp", "credit-applications"): ResourceSpec(
        prefix="erp",
        resource="credit-applications",
        model=CreditApplication,
        serializer=serialize_credit_application,
        order_by=(CreditApplication.id.asc(),),
        date_column=CreditApplication.applied_on,
        supplier_filter=lambda stmt, sid: stmt.join(CreditNote, CreditNote.id == CreditApplication.credit_id).where(
            CreditNote.supplier_id == sid
        ),
    ),
}


def _check_not_initializing_and_epoch(session: Session) -> int:
    current: Run | None = get_current_run(session)
    if current is not None:
        if current.status == "INITIALIZING":
            raise ApiError(409, "INITIALIZING", "Environment is currently initializing; retry shortly")
        return current.epoch
    return get_latest_epoch(session)


def _parse_utc_timestamp(raw: str) -> datetime:
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ApiError(422, "INVALID_TIMESTAMP", f"Invalid ISO-8601 UTC timestamp: {raw}") from exc
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_iso_date(raw: str, param_name: str) -> date:
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ApiError(422, "INVALID_DATE", f"Invalid ISO date for {param_name}: {raw}") from exc


def _get_session(request: Request):
    factory = request.app.state.session_factory
    session: Session = factory()
    try:
        yield session
    finally:
        session.close()


@router.get("/changes", tags=["source-changes"])
def get_changes(
    cursor: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=100),
    session: Session = Depends(_get_session),
) -> dict[str, Any]:
    """Incremental source change ledger (logged from first write; full cursor hardening in Stage 05)."""
    epoch = _check_not_initializing_and_epoch(session)
    if cursor is None:
        cursor_epoch = epoch
        last_seq = 0
    else:
        parts = cursor.split(":", 1)
        if len(parts) != 2:
            raise ApiError(422, "INVALID_CURSOR", "Cursor must use format '<epoch>:<sequence>'")
        try:
            cursor_epoch = int(parts[0])
            last_seq = int(parts[1])
        except ValueError as exc:
            raise ApiError(422, "INVALID_CURSOR", "Cursor epoch and sequence must be integers") from exc
        if cursor_epoch < 0 or last_seq < 0:
            raise ApiError(422, "INVALID_CURSOR", "Cursor values must be non-negative")
        if cursor_epoch != epoch:
            raise ApiError(
                409,
                "RESET_REQUIRED",
                f"Cursor epoch {cursor_epoch} does not match active epoch {epoch}; resnapshot required",
            )

    stmt = (
        select(SourceChange)
        .where(and_(SourceChange.epoch == epoch, SourceChange.sequence > last_seq))
        .order_by(SourceChange.sequence.asc())
        .limit(limit + 1)
    )
    rows = list(session.scalars(stmt).all())
    has_more = len(rows) > limit
    page = rows[:limit]
    next_seq = page[-1].sequence if page else last_seq

    return {
        "epoch": epoch,
        "changes": [
            {
                "sequence": r.sequence,
                "resource": r.resource,
                "source_id": r.source_id,
                "operation": r.operation,
                "changed_at": fmt_dt(r.changed_at),
            }
            for r in page
        ],
        "next_cursor": f"{epoch}:{next_seq}",
        "has_more": has_more,
    }


@router.get("/dms/documents/{document_id}/download", tags=["source-dms"])
def download_document(
    document_id: str,
    request: Request,
    session: Session = Depends(_get_session),
) -> Response:
    """Download verified immutable DMS document bytes with SHA-256 check."""
    _check_not_initializing_and_epoch(session)
    doc = session.get(Document, document_id)
    if doc is None:
        raise ApiError(404, "NOT_FOUND", f"Document '{document_id}' not found")
    data = read_and_verify_document(
        request.app.state.settings.storage_root,
        doc.relative_path,
        doc.sha256,
    )
    ext = doc.relative_path.rsplit(".", 1)[-1] if "." in doc.relative_path else "bin"
    filename = f"{doc.id}.{ext}"
    return Response(
        content=data,
        media_type=doc.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-SHA256": doc.sha256,
        },
    )


@router.get("/{prefix}/{resource}", tags=["source-records"])
def list_source_records(
    prefix: str,
    resource: str,
    request: Request,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    supplier_id: str | None = Query(default=None),
    plant_id: str | None = Query(default=None),
    from_date: str | None = Query(default=None),
    to_date: str | None = Query(default=None),
    updated_since: str | None = Query(default=None),
    session: Session = Depends(_get_session),
) -> dict[str, Any]:
    if prefix == "control":
        raise ApiError(404, "NOT_FOUND", "Resource not found")

    spec = RESOURCE_REGISTRY.get((prefix, resource))
    if spec is None:
        raise ApiError(404, "NOT_FOUND", f"Source resource '{prefix}/{resource}' is not available")

    unknown_params = sorted(set(request.query_params.keys()) - ALLOWED_QUERY_PARAMS)
    if unknown_params:
        raise ApiError(
            422,
            "UNSUPPORTED_FILTER",
            f"Unsupported query parameter(s): {', '.join(unknown_params)}",
        )

    epoch = _check_not_initializing_and_epoch(session)
    stmt = select(spec.model)

    if supplier_id is not None:
        if spec.supplier_filter is None:
            raise ApiError(
                422,
                "UNSUPPORTED_FILTER",
                f"Filter 'supplier_id' is not supported for {prefix}/{resource}",
            )
        stmt = spec.supplier_filter(stmt, supplier_id)

    if plant_id is not None:
        if spec.plant_filter is None:
            raise ApiError(
                422,
                "UNSUPPORTED_FILTER",
                f"Filter 'plant_id' is not supported for {prefix}/{resource}",
            )
        stmt = spec.plant_filter(stmt, plant_id)

    if from_date is not None:
        if spec.date_column is None:
            raise ApiError(
                422,
                "UNSUPPORTED_FILTER",
                f"Filter 'from_date' is not supported for {prefix}/{resource}",
            )
        stmt = stmt.where(spec.date_column >= _parse_iso_date(from_date, "from_date"))

    if to_date is not None:
        if spec.date_column is None:
            raise ApiError(
                422,
                "UNSUPPORTED_FILTER",
                f"Filter 'to_date' is not supported for {prefix}/{resource}",
            )
        stmt = stmt.where(spec.date_column < _parse_iso_date(to_date, "to_date"))

    if updated_since is not None:
        ts = _parse_utc_timestamp(updated_since)
        stmt = stmt.where(spec.model.updated_at >= ts)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = int(session.scalar(count_stmt) or 0)

    page_stmt = stmt.order_by(*spec.order_by).limit(limit).offset(offset)
    rows = session.scalars(page_stmt).all()

    return {
        "source": prefix,
        "resource": resource,
        "data": [spec.serializer(r) for r in rows],
        "pagination": {
            "limit": limit,
            "offset": offset,
            "total": total,
        },
        "epoch": epoch,
    }


@router.get("/{prefix}/{resource}/{record_id:path}", tags=["source-records"])
def get_source_record(
    prefix: str,
    resource: str,
    record_id: str,
    session: Session = Depends(_get_session),
) -> dict[str, Any]:
    if prefix == "control":
        raise ApiError(404, "NOT_FOUND", "Resource not found")

    spec = RESOURCE_REGISTRY.get((prefix, resource))
    if spec is None:
        raise ApiError(404, "NOT_FOUND", f"Source resource '{prefix}/{resource}' is not available")

    epoch = _check_not_initializing_and_epoch(session)

    if spec.composite_parser is not None:
        pk = spec.composite_parser(record_id)
        if pk is None:
            raise ApiError(404, "NOT_FOUND", f"Record '{record_id}' not found in {prefix}/{resource}")
        row = session.get(spec.model, pk)
    else:
        row = session.get(spec.model, record_id)

    if row is None:
        raise ApiError(404, "NOT_FOUND", f"Record '{record_id}' not found in {prefix}/{resource}")

    return {
        "source": prefix,
        "resource": resource,
        "data": spec.serializer(row),
        "epoch": epoch,
    }
