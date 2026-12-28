"""Persistent Stage 02 event runner, synthetic clock controls, and idempotent handlers."""

from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import acquire_source_mutator_lock
from app.documents import (
    read_and_verify_document,
    render_email,
    render_pdf,
    resolve_safe_storage_path,
    substitute_template,
    write_document_atomic,
)
from app.errors import ApiError
from app.generation import _append_change
from app.models import (
    Assignment,
    Claim,
    ConfigVersion,
    Contract,
    ContractVersion,
    CreditApplication,
    CreditNote,
    Document,
    DocumentLink,
    Email,
    EmailAttachment,
    Event,
    EventAction,
    Inspection,
    Invoice,
    InvoiceLine,
    PaymentApplication,
    PoLine,
    PurchaseOrder,
    Receipt,
    ReplacementReceipt,
    ReplacementRequest,
    Run,
    SettlementAgreement,
    Supplier,
    TemplateVersion,
    TimeApproval,
    TimeEntry,
    WorkOrder,
)
from app.serializers import fmt_dt
from app.services import get_current_run, get_latest_epoch
from app.settings import Settings
from app.validation import quantize_money

D = Decimal
MAX_EVENT_ATTEMPTS = 3


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _cleanup_created_files(storage_root: Path, relative_paths: list[str]) -> None:
    for rel in relative_paths:
        try:
            path = resolve_safe_storage_path(storage_root, rel)
            if path.is_file():
                os.unlink(path)
        except Exception:
            pass


def _get_latest_template(session: Session, template_key: str) -> TemplateVersion:
    tv = session.scalar(
        select(TemplateVersion)
        .where(TemplateVersion.template_key == template_key)
        .order_by(TemplateVersion.version.desc())
    )
    if tv is None:
        raise ApiError(422, "TEMPLATE_NOT_FOUND", f"No persisted template version for '{template_key}'")
    return tv


def _require_active_run(session: Session, expected_epoch: int, allow_paused: bool = True) -> Run:
    run = get_current_run(session)
    if run is None:
        latest = get_latest_epoch(session)
        raise ApiError(
            409,
            "NO_ACTIVE_RUN",
            f"No active run initialized (latest epoch {latest})",
        )
    if expected_epoch != run.epoch:
        raise ApiError(
            409,
            "STALE_EPOCH",
            f"Expected epoch {expected_epoch} does not match active epoch {run.epoch}",
        )
    if run.status == "INITIALIZING":
        raise ApiError(409, "INITIALIZING", "Environment is currently initializing")
    if not allow_paused and run.status == "PAUSED":
        raise ApiError(409, "RUN_PAUSED", "Run is paused; resume before advancing the synthetic clock")
    return run


def _record_action(
    session: Session,
    event: Event,
    rule_key: str,
    action_type: str,
    result_id: str | None,
) -> EventAction:
    existing = session.scalar(
        select(EventAction).where(
            EventAction.event_id == event.id,
            EventAction.rule_key == rule_key,
            EventAction.config_id == event.config_id,
            EventAction.action_type == action_type,
        )
    )
    if existing is not None:
        return existing
    action = EventAction(
        id=f"ACT-{event.id}-{rule_key}-{action_type}",
        event_id=event.id,
        rule_key=rule_key,
        config_id=event.config_id,
        action_type=action_type,
        result_id=result_id,
        status="SUCCEEDED",
    )
    session.add(action)
    session.flush()
    return action


def _handle_create_invoice(
    session: Session,
    settings: Settings,
    run: Run,
    event: Event,
    created_files: list[str],
) -> tuple[str, list[str]]:
    payload = event.payload
    inv_id = str(payload["id"])
    po_id = str(payload["po_id"])
    qty = D(str(payload["quantity"]))
    unit_price = D(str(payload["unit_price"]))
    inv_on = date.fromisoformat(str(payload["invoice_on"]))
    rec_on = date.fromisoformat(str(payload["received_on"]))
    channel = str(payload["submission_channel"])
    event_ts = _ensure_utc(event.due_at)

    if channel not in ("EMAIL", "PORTAL"):
        raise ApiError(422, "INVALID_CHANNEL", f"Unsupported submission channel: {channel}")
    if qty <= 0 or unit_price < 0:
        raise ApiError(422, "INVALID_QUANTITY", f"Invalid quantity/unit_price for invoice {inv_id}")
    if rec_on < inv_on:
        raise ApiError(422, "INVALID_DATE", f"Invoice {inv_id} received_on precedes invoice_on")

    po = session.get(PurchaseOrder, po_id)
    if po is None:
        raise ApiError(422, "FK_VIOLATION", f"PO '{po_id}' does not exist for invoice {inv_id}")
    po_line = session.scalar(select(PoLine).where(PoLine.po_id == po_id).order_by(PoLine.line_no.asc()))
    if po_line is None:
        raise ApiError(422, "FK_VIOLATION", f"PO '{po_id}' has no PO lines")
    if session.get(Invoice, inv_id) is not None:
        raise ApiError(409, "DUPLICATE_INVOICE", f"Invoice '{inv_id}' already exists")

    line_total = quantize_money(qty * unit_price)
    doc_id = f"DOC-{inv_id}"

    # Render invoice PDF BEFORE persisting metadata or emitting INVOICE_CREATED
    tv = _get_latest_template(session, "invoice")
    rendered = substitute_template(
        tv.content,
        {
            "title": f"Invoice {inv_id}",
            "date": inv_on.isoformat(),
            "invoice_id": inv_id,
            "po_id": po_id,
            "quantity": str(payload["quantity"]),
            "unit_price": format(quantize_money(unit_price), "f"),
            "total": format(line_total, "f"),
            "channel": channel,
        },
    )
    pdf_bytes = render_pdf(rendered, title=f"Invoice {inv_id}")
    rel_path, sha256_hex, size_bytes = write_document_atomic(
        storage_root=settings.storage_root,
        epoch=run.epoch,
        doc_id=doc_id,
        extension="pdf",
        data=pdf_bytes,
    )
    created_files.append(rel_path)

    inv = Invoice(
        id=inv_id,
        po_id=po_id,
        invoice_no=inv_id,
        invoice_on=inv_on,
        received_on=rec_on,
        currency="INR",
        status="APPROVED",
        total=line_total,
        submission_channel=channel,
        updated_at=event_ts,
    )
    session.add(inv)
    session.flush()
    _append_change(session, run.epoch, "erp/invoices", inv.id, "UPSERT", event_ts)

    inv_line = InvoiceLine(
        id=f"{inv_id}-1",
        invoice_id=inv_id,
        line_no=1,
        po_line_id=po_line.id,
        quantity=qty,
        unit_price=unit_price,
        line_total=line_total,
        updated_at=event_ts,
    )
    session.add(inv_line)
    session.flush()
    _append_change(session, run.epoch, "erp/invoice-lines", inv_line.id, "UPSERT", event_ts)

    doc = Document(
        id=doc_id,
        logical_key=doc_id,
        version_no=1,
        document_type="INVOICE",
        title=f"Invoice {inv_id}",
        media_type="application/pdf",
        relative_path=rel_path,
        sha256=sha256_hex,
        size_bytes=size_bytes,
        issued_on=inv_on,
        updated_at=event_ts,
    )
    session.add(doc)
    session.flush()
    _append_change(session, run.epoch, "dms/documents", doc.id, "UPSERT", event_ts)

    link = DocumentLink(
        document_id=doc.id,
        target_kind="INVOICE",
        target_id=inv.id,
        updated_at=event_ts,
    )
    session.add(link)
    session.flush()
    _append_change(session, run.epoch, "dms/document-links", f"{doc.id}:INVOICE:{inv.id}", "UPSERT", event_ts)

    _record_action(session, event, "source", "CREATE_INVOICE", inv.id)

    enqueued: list[str] = []
    # Evaluate persisted config event rules for INVOICE_CREATED
    cfg = session.get(ConfigVersion, event.config_id)
    rules = cfg.body.get("event_rules", []) if cfg is not None else []
    for rule in rules:
        if (
            rule.get("event_type") == "INVOICE_CREATED"
            and rule.get("enabled") is True
            and rule.get("action") == "GENERATE_INVOICE_EMAIL"
            and rule.get("condition", {}).get("submission_channel") == channel
        ):
            follow_key = f"email-{inv_id.lower()}"
            existing_follow = session.scalar(
                select(Event).where(Event.run_id == run.id, Event.event_key == follow_key)
            )
            if existing_follow is None:
                delay_mins = int(rule.get("delay_minutes", 10))
                follow_due = event_ts + timedelta(minutes=delay_mins)
                follow_event = Event(
                    id=f"EVT-E{run.epoch}-{follow_key}",
                    run_id=run.id,
                    event_key=follow_key,
                    event_type="GENERATE_INVOICE_EMAIL",
                    due_at=follow_due,
                    config_id=event.config_id,
                    payload={
                        "invoice_id": inv.id,
                        "document_id": doc.id,
                        "po_id": po.id,
                        "supplier_id": po.supplier_id,
                        "total": format(line_total, "f"),
                        "template_key": str(rule.get("template_key", "invoice_email")),
                        "rule_key": str(rule.get("key", "invoice-email")),
                        "source_event_id": event.id,
                    },
                    status="PENDING",
                    attempts=0,
                    created_at=event_ts,
                )
                session.add(follow_event)
                session.flush()
                enqueued.append(follow_key)
                _record_action(session, event, str(rule.get("key", "invoice-email")), "ENQUEUE_EMAIL", follow_event.id)

    return inv.id, enqueued


def _handle_generate_invoice_email(
    session: Session,
    settings: Settings,
    run: Run,
    event: Event,
    created_files: list[str],
) -> tuple[str, list[str]]:
    payload = event.payload
    inv_id = str(payload["invoice_id"])
    inv_doc_id = str(payload["document_id"])
    tpl_key = str(payload.get("template_key", "invoice_email"))
    event_ts = _ensure_utc(event.due_at)

    inv = session.get(Invoice, inv_id)
    if inv is None:
        raise ApiError(422, "MISSING_INVOICE", f"Invoice '{inv_id}' not found for email generation")
    inv_doc = session.get(Document, inv_doc_id)
    if inv_doc is None:
        raise ApiError(422, "MISSING_INVOICE_DOC", f"Invoice PDF document '{inv_doc_id}' not found")
    po = session.get(PurchaseOrder, inv.po_id)
    if po is None:
        raise ApiError(422, "FK_VIOLATION", f"PO '{inv.po_id}' not found")
    supplier = session.get(Supplier, po.supplier_id)
    if supplier is None:
        raise ApiError(422, "FK_VIOLATION", f"Supplier '{po.supplier_id}' not found")

    # Verify exact stored PDF attachment bytes before composing EML
    attachment_bytes = read_and_verify_document(
        settings.storage_root,
        inv_doc.relative_path,
        inv_doc.sha256,
    )

    tv = _get_latest_template(session, tpl_key)
    body = substitute_template(
        tv.content,
        {
            "invoice_id": inv.id,
            "po_id": po.id,
            "total": format(inv.total, "f"),
        },
    )

    email_id = f"EML-{inv.id}"
    eml_doc_id = f"DOC-EML-{inv.id}"
    sender = "ap@kaw.example"
    recipient = supplier.email
    subject = f"Invoice {inv.id} for {po.id}"
    message_id = f"<{email_id}.e{run.epoch}@kaw.example>"
    attachment_filename = f"{inv.id}.pdf"

    eml_bytes = render_email(
        body=body,
        sender=sender,
        recipient=recipient,
        subject=subject,
        attachment_bytes=attachment_bytes,
        attachment_filename=attachment_filename,
        sent_at=event_ts,
        message_id=message_id,
    )
    rel_path, sha256_hex, size_bytes = write_document_atomic(
        storage_root=settings.storage_root,
        epoch=run.epoch,
        doc_id=eml_doc_id,
        extension="eml",
        data=eml_bytes,
    )
    created_files.append(rel_path)

    eml_doc = Document(
        id=eml_doc_id,
        logical_key=eml_doc_id,
        version_no=1,
        document_type="INVOICE_EMAIL",
        title=subject,
        media_type="message/rfc822",
        relative_path=rel_path,
        sha256=sha256_hex,
        size_bytes=size_bytes,
        issued_on=event_ts.date(),
        updated_at=event_ts,
    )
    session.add(eml_doc)
    session.flush()
    _append_change(session, run.epoch, "dms/documents", eml_doc.id, "UPSERT", event_ts)

    email_row = Email(
        id=email_id,
        document_id=eml_doc.id,
        sender=sender,
        recipient=recipient,
        subject=subject,
        sent_at=event_ts,
        source_event_id=event.id,
        updated_at=event_ts,
    )
    session.add(email_row)
    session.flush()
    _append_change(session, run.epoch, "dms/emails", email_row.id, "UPSERT", event_ts)

    att = EmailAttachment(
        email_id=email_row.id,
        document_id=inv_doc.id,
        updated_at=event_ts,
    )
    session.add(att)
    session.flush()
    _append_change(
        session,
        run.epoch,
        "dms/email-attachments",
        f"{email_row.id}:{inv_doc.id}",
        "UPSERT",
        event_ts,
    )

    for tgt_kind, tgt_id in (("EMAIL", email_row.id), ("INVOICE", inv.id)):
        link = DocumentLink(
            document_id=eml_doc.id,
            target_kind=tgt_kind,
            target_id=tgt_id,
            updated_at=event_ts,
        )
        session.add(link)
        session.flush()
        _append_change(
            session,
            run.epoch,
            "dms/document-links",
            f"{eml_doc.id}:{tgt_kind}:{tgt_id}",
            "UPSERT",
            event_ts,
        )

    _record_action(session, event, str(payload.get("rule_key", "invoice-email")), "GENERATE_INVOICE_EMAIL", email_row.id)
    return email_row.id, []


def _handle_accept_replacement(
    session: Session,
    settings: Settings,
    run: Run,
    event: Event,
    created_files: list[str],
) -> tuple[str, list[str]]:
    payload = event.payload
    receipt_id = str(payload["receipt_id"])
    request_id = str(payload["request_id"])
    qty = D(str(payload["quantity"]))
    event_ts = _ensure_utc(event.due_at)
    event_date = event_ts.date()

    if qty <= 0:
        raise ApiError(422, "INVALID_QUANTITY", f"Replacement quantity must be positive for {receipt_id}")

    rr = session.get(ReplacementRequest, request_id)
    if rr is None:
        raise ApiError(422, "FK_VIOLATION", f"Replacement request '{request_id}' not found")
    orig_insp = session.get(Inspection, rr.inspection_id)
    if orig_insp is None:
        raise ApiError(422, "FK_VIOLATION", f"Original inspection '{rr.inspection_id}' not found")
    orig_receipt = session.get(Receipt, orig_insp.receipt_id)
    if orig_receipt is None:
        raise ApiError(422, "FK_VIOLATION", f"Original receipt '{orig_insp.receipt_id}' not found")
    if event_date < rr.notice_on:
        raise ApiError(422, "INVALID_DATE", f"Replacement receipt {receipt_id} precedes notice date {rr.notice_on}")

    existing_accepted = session.scalar(
        select(func.coalesce(func.sum(Inspection.accepted_quantity), 0))
        .join(ReplacementReceipt, ReplacementReceipt.receipt_id == Inspection.receipt_id)
        .where(ReplacementReceipt.request_id == request_id)
    )
    if D(str(existing_accepted)) + qty > rr.requested_quantity:
        raise ApiError(
            422,
            "REPLACEMENT_OVERFILL",
            f"Replacement {receipt_id} ({qty}) exceeds remaining requested quantity on {request_id}",
        )

    if session.get(Receipt, receipt_id) is not None:
        raise ApiError(409, "DUPLICATE_RECEIPT", f"Receipt '{receipt_id}' already exists")

    insp_id = f"QI-{receipt_id}"
    doc_id = f"DOC-{insp_id}"

    # Render replacement inspection PDF first
    tv = _get_latest_template(session, "inspection")
    rendered = substitute_template(
        tv.content,
        {
            "title": f"Inspection {receipt_id} (Replacement for {rr.id})",
            "date": event_date.isoformat(),
            "receipt_id": receipt_id,
            "po_line_id": orig_receipt.po_line_id,
            "received": str(payload["quantity"]),
            "accepted": str(payload["quantity"]),
            "rejected": "0",
            "reason": "Accepted replacement",
        },
    )
    pdf_bytes = render_pdf(rendered, title=f"Inspection {receipt_id}")
    rel_path, sha256_hex, size_bytes = write_document_atomic(
        storage_root=settings.storage_root,
        epoch=run.epoch,
        doc_id=doc_id,
        extension="pdf",
        data=pdf_bytes,
    )
    created_files.append(rel_path)

    rec = Receipt(
        id=receipt_id,
        po_line_id=orig_receipt.po_line_id,
        received_on=event_date,
        quantity=qty,
        updated_at=event_ts,
    )
    session.add(rec)
    session.flush()
    _append_change(session, run.epoch, "erp/receipts", rec.id, "UPSERT", event_ts)

    insp = Inspection(
        id=insp_id,
        receipt_id=receipt_id,
        inspected_on=event_date,
        inspected_quantity=qty,
        accepted_quantity=qty,
        rejected_quantity=D("0"),
        sample_quantity=None,
        reason="Accepted replacement",
        approved_by="Quality Supervisor",
        updated_at=event_ts,
    )
    session.add(insp)
    session.flush()
    _append_change(session, run.epoch, "qms/inspections", insp.id, "UPSERT", event_ts)

    rep_link = ReplacementReceipt(
        request_id=rr.id,
        receipt_id=rec.id,
        updated_at=event_ts,
    )
    session.add(rep_link)
    session.flush()
    _append_change(session, run.epoch, "qms/replacement-receipts", f"{rr.id}:{rec.id}", "UPSERT", event_ts)

    doc = Document(
        id=doc_id,
        logical_key=doc_id,
        version_no=1,
        document_type="INSPECTION",
        title=f"Inspection {receipt_id}",
        media_type="application/pdf",
        relative_path=rel_path,
        sha256=sha256_hex,
        size_bytes=size_bytes,
        issued_on=event_date,
        updated_at=event_ts,
    )
    session.add(doc)
    session.flush()
    _append_change(session, run.epoch, "dms/documents", doc.id, "UPSERT", event_ts)

    for tgt_kind, tgt_id in (
        ("RECEIPT", rec.id),
        ("INSPECTION", insp.id),
        ("REPLACEMENT", rr.id),
    ):
        link = DocumentLink(
            document_id=doc.id,
            target_kind=tgt_kind,
            target_id=tgt_id,
            updated_at=event_ts,
        )
        session.add(link)
        session.flush()
        _append_change(
            session,
            run.epoch,
            "dms/document-links",
            f"{doc.id}:{tgt_kind}:{tgt_id}",
            "UPSERT",
            event_ts,
        )

    _record_action(session, event, "source", "ACCEPT_REPLACEMENT", rec.id)
    return rec.id, []


def _handle_add_service_approvals(
    session: Session,
    settings: Settings,
    run: Run,
    event: Event,
    created_files: list[str],
) -> tuple[str, list[str]]:
    payload = event.payload
    wo_id = str(payload["work_order_id"])
    approvals_spec = list(payload["approvals"])
    event_ts = _ensure_utc(event.due_at)
    event_date = event_ts.date()

    wo = session.get(WorkOrder, wo_id)
    if wo is None:
        raise ApiError(422, "FK_VIOLATION", f"Work order '{wo_id}' not found")
    if not approvals_spec:
        raise ApiError(422, "EMPTY_APPROVALS", "approvals list cannot be empty")

    total_added = D("0")
    entry_lines: list[str] = []
    added_ids: list[str] = []

    for spec in approvals_spec:
        te_id = str(spec["id"])
        assign_id = str(spec["assignment_id"])
        work_on = date.fromisoformat(str(spec["work_on"]))
        hours = D(str(spec["hours"]))
        kind = str(spec["kind"])

        if kind not in ("ONSITE", "SUBSTITUTE", "OFFSITE"):
            raise ApiError(422, "INVALID_WORK_KIND", f"Invalid work_kind '{kind}' for {te_id}")
        if hours <= 0 or hours > 24:
            raise ApiError(422, "INVALID_HOURS", f"Invalid hours {hours} for {te_id}")

        assign = session.get(Assignment, assign_id)
        if assign is None or assign.work_order_id != wo_id:
            raise ApiError(422, "FK_VIOLATION", f"Assignment '{assign_id}' invalid for work order '{wo_id}'")
        if work_on < assign.starts_on or work_on > assign.ends_on:
            raise ApiError(422, "INVALID_DATE", f"Work date {work_on} outside assignment '{assign_id}' window")
        if event_date < work_on:
            raise ApiError(422, "INVALID_DATE", f"Approval date {event_date} precedes work date {work_on}")
        if session.get(TimeEntry, te_id) is not None:
            raise ApiError(409, "DUPLICATE_TIME_ENTRY", f"Time entry '{te_id}' already exists")

        existing_daily = D(
            str(
                session.scalar(
                    select(func.coalesce(func.sum(TimeEntry.hours), 0))
                    .join(Assignment, Assignment.id == TimeEntry.assignment_id)
                    .where(
                        Assignment.resource_id == assign.resource_id,
                        TimeEntry.work_on == work_on,
                    )
                )
            )
        )
        if existing_daily + hours > 24:
            raise ApiError(
                422,
                "DAILY_HOURS_EXCEEDED",
                f"Resource '{assign.resource_id}' would exceed 24h on {work_on}",
            )

        reason = (
            "Authorized substitute shift"
            if kind == "SUBSTITUTE"
            else "Authorized offsite work"
            if kind == "OFFSITE"
            else "Approved on-site shift"
        )

        te = TimeEntry(
            id=te_id,
            assignment_id=assign_id,
            work_on=work_on,
            hours=hours,
            work_kind=kind,
            updated_at=event_ts,
        )
        session.add(te)
        session.flush()
        _append_change(session, run.epoch, "wfm/time-entries", te.id, "UPSERT", event_ts)

        ta = TimeApproval(
            id=f"APR-{te_id}",
            time_entry_id=te_id,
            approved_hours=hours,
            approved_on=event_date,
            approved_by="Maintenance Supervisor",
            reason=reason,
            updated_at=event_ts,
        )
        session.add(ta)
        session.flush()
        _append_change(session, run.epoch, "wfm/time-approvals", ta.id, "UPSERT", event_ts)

        total_added += hours
        added_ids.append(te_id)
        entry_lines.append(f"{te_id} | {assign.resource_id} | {work_on.isoformat()} | {format(hours, 'f')} | {kind} | {reason}")

    doc_id = f"DOC-SAPPR-{wo_id}"
    tv = _get_latest_template(session, "service_approval")
    rendered = substitute_template(
        tv.content,
        {
            "title": f"Service Exception Approval {wo_id}",
            "date": event_date.isoformat(),
            "work_order_id": wo_id,
            "approved_hours": format(total_added, "f"),
            "entry_lines": "\n".join(entry_lines),
        },
    )
    pdf_bytes = render_pdf(rendered, title=f"Service Exception Approval {wo_id}")
    rel_path, sha256_hex, size_bytes = write_document_atomic(
        storage_root=settings.storage_root,
        epoch=run.epoch,
        doc_id=doc_id,
        extension="pdf",
        data=pdf_bytes,
    )
    created_files.append(rel_path)

    doc = Document(
        id=doc_id,
        logical_key=doc_id,
        version_no=1,
        document_type="SERVICE_APPROVAL",
        title=f"Service Exception Approval {wo_id}",
        media_type="application/pdf",
        relative_path=rel_path,
        sha256=sha256_hex,
        size_bytes=size_bytes,
        issued_on=event_date,
        updated_at=event_ts,
    )
    session.add(doc)
    session.flush()
    _append_change(session, run.epoch, "dms/documents", doc.id, "UPSERT", event_ts)

    for tgt_kind, tgt_id in [("WORK_ORDER", wo_id)] + [("TIME_ENTRY", tid) for tid in added_ids]:
        link = DocumentLink(
            document_id=doc.id,
            target_kind=tgt_kind,
            target_id=tgt_id,
            updated_at=event_ts,
        )
        session.add(link)
        session.flush()
        _append_change(
            session,
            run.epoch,
            "dms/document-links",
            f"{doc.id}:{tgt_kind}:{tgt_id}",
            "UPSERT",
            event_ts,
        )

    _record_action(session, event, "source", "ADD_SERVICE_APPROVALS", doc.id)
    return doc.id, []


def _handle_create_approved_claim(
    session: Session,
    _settings: Settings,
    run: Run,
    event: Event,
    _created_files: list[str],
) -> tuple[str, list[str]]:
    payload = event.payload
    claim_id = str(payload["id"])
    cv_id = str(payload["contract_version_id"])
    sup_id = str(payload["supplier_id"])
    p_from = date.fromisoformat(str(payload["period_from"]))
    p_to = date.fromisoformat(str(payload["period_to"]))
    claimed = quantize_money(payload["claimed_amount"])
    approved = quantize_money(payload["approved_amount"])
    event_ts = _ensure_utc(event.due_at)
    event_date = event_ts.date()

    cv = session.get(ContractVersion, cv_id)
    sup = session.get(Supplier, sup_id)
    if cv is None or sup is None:
        raise ApiError(422, "FK_VIOLATION", f"Claim '{claim_id}' references missing contract version or supplier")
    contract = session.get(Contract, cv.contract_id)
    if contract is not None and contract.supplier_id != sup_id:
        raise ApiError(422, "SUPPLIER_MISMATCH", f"Claim '{claim_id}' supplier mismatch with contract")
    if p_to <= p_from:
        raise ApiError(422, "INVALID_DATE_RANGE", f"Claim '{claim_id}' period_to must exceed period_from")
    if claimed <= 0 or approved < 0 or approved > claimed:
        raise ApiError(422, "INVALID_AMOUNT", f"Claim '{claim_id}' approved_amount must be in [0, claimed_amount]")
    if session.get(Claim, claim_id) is not None:
        raise ApiError(409, "DUPLICATE_CLAIM", f"Claim '{claim_id}' already exists")

    claim = Claim(
        id=claim_id,
        contract_version_id=cv_id,
        supplier_id=sup_id,
        claim_kind=str(payload.get("claim_kind", "REBATE")),
        period_from=p_from,
        period_to=p_to,
        opened_on=event_date,
        claimed_amount=claimed,
        approved_amount=approved,
        status="APPROVED",
        updated_at=event_ts,
    )
    session.add(claim)
    session.flush()
    _append_change(session, run.epoch, "erp/claims", claim.id, "UPSERT", event_ts)
    _record_action(session, event, "source", "CREATE_APPROVED_CLAIM", claim.id)
    return claim.id, []


def _handle_agree_settlement(
    session: Session,
    _settings: Settings,
    run: Run,
    event: Event,
    _created_files: list[str],
) -> tuple[str, list[str]]:
    payload = event.payload
    set_id = str(payload["id"])
    claim_id = str(payload["claim_id"])
    amount = quantize_money(payload["amount"])
    event_ts = _ensure_utc(event.due_at)
    event_date = event_ts.date()

    claim = session.get(Claim, claim_id)
    if claim is None:
        raise ApiError(422, "FK_VIOLATION", f"Claim '{claim_id}' not found")
    if claim.approved_amount is None:
        raise ApiError(422, "CLAIM_NOT_APPROVED", f"Claim '{claim_id}' has no approved amount")
    if amount <= 0:
        raise ApiError(422, "INVALID_AMOUNT", f"Settlement '{set_id}' amount must be positive")
    if session.get(SettlementAgreement, set_id) is not None:
        raise ApiError(409, "DUPLICATE_SETTLEMENT", f"Settlement '{set_id}' already exists")

    existing_agreed = quantize_money(
        session.scalar(
            select(func.coalesce(func.sum(SettlementAgreement.agreed_amount), 0)).where(
                SettlementAgreement.claim_id == claim_id
            )
        )
    )
    if existing_agreed + amount > claim.approved_amount:
        raise ApiError(
            422,
            "CLAIM_OVERAGREEMENT",
            f"Settlement '{set_id}' ({amount}) exceeds remaining approved amount on '{claim_id}'",
        )

    settlement = SettlementAgreement(
        id=set_id,
        claim_id=claim_id,
        agreed_on=event_date,
        agreed_amount=amount,
        updated_at=event_ts,
    )
    session.add(settlement)
    session.flush()
    _append_change(session, run.epoch, "erp/settlement-agreements", settlement.id, "UPSERT", event_ts)
    _record_action(session, event, "source", "AGREE_SETTLEMENT", settlement.id)
    return settlement.id, []


def _handle_issue_credit(
    session: Session,
    settings: Settings,
    run: Run,
    event: Event,
    created_files: list[str],
) -> tuple[str, list[str]]:
    payload = event.payload
    credit_id = str(payload["id"])
    settlement_id = str(payload["settlement_id"])
    sup_id = str(payload["supplier_id"])
    amount = quantize_money(payload["amount"])
    reason = str(payload.get("reason", "Agreed rebate settlement"))
    event_ts = _ensure_utc(event.due_at)
    event_date = event_ts.date()

    settlement = session.get(SettlementAgreement, settlement_id)
    if settlement is None:
        raise ApiError(422, "FK_VIOLATION", f"Settlement '{settlement_id}' not found")
    claim = session.get(Claim, settlement.claim_id)
    if claim is None or claim.supplier_id != sup_id:
        raise ApiError(422, "SUPPLIER_MISMATCH", f"Credit '{credit_id}' supplier mismatch with claim")
    if amount <= 0:
        raise ApiError(422, "INVALID_AMOUNT", f"Credit '{credit_id}' amount must be positive")
    if session.get(CreditNote, credit_id) is not None:
        raise ApiError(409, "DUPLICATE_CREDIT", f"Credit note '{credit_id}' already exists")

    existing_issued = quantize_money(
        session.scalar(
            select(func.coalesce(func.sum(CreditNote.amount), 0)).where(
                CreditNote.settlement_id == settlement_id
            )
        )
    )
    if existing_issued + amount > settlement.agreed_amount:
        raise ApiError(
            422,
            "SETTLEMENT_OVERISSUE",
            f"Credit '{credit_id}' ({amount}) exceeds remaining agreed settlement '{settlement_id}'",
        )

    doc_id = f"DOC-{credit_id}"
    tv = _get_latest_template(session, "credit")
    rendered = substitute_template(
        tv.content,
        {
            "title": f"Credit Note {credit_id}",
            "date": event_date.isoformat(),
            "credit_id": credit_id,
            "supplier_id": sup_id,
            "amount": format(amount, "f"),
            "reason": reason,
        },
    )
    pdf_bytes = render_pdf(rendered, title=f"Credit Note {credit_id}")
    rel_path, sha256_hex, size_bytes = write_document_atomic(
        storage_root=settings.storage_root,
        epoch=run.epoch,
        doc_id=doc_id,
        extension="pdf",
        data=pdf_bytes,
    )
    created_files.append(rel_path)

    credit = CreditNote(
        id=credit_id,
        supplier_id=sup_id,
        settlement_id=settlement_id,
        issued_on=event_date,
        currency="INR",
        amount=amount,
        reason=reason,
        updated_at=event_ts,
    )
    session.add(credit)
    session.flush()
    _append_change(session, run.epoch, "erp/credit-notes", credit.id, "UPSERT", event_ts)

    doc = Document(
        id=doc_id,
        logical_key=doc_id,
        version_no=1,
        document_type="CREDIT",
        title=f"Credit Note {credit_id}",
        media_type="application/pdf",
        relative_path=rel_path,
        sha256=sha256_hex,
        size_bytes=size_bytes,
        issued_on=event_date,
        updated_at=event_ts,
    )
    session.add(doc)
    session.flush()
    _append_change(session, run.epoch, "dms/documents", doc.id, "UPSERT", event_ts)

    for tgt_kind, tgt_id in (("CREDIT", credit.id), ("SETTLEMENT", settlement_id)):
        link = DocumentLink(
            document_id=doc.id,
            target_kind=tgt_kind,
            target_id=tgt_id,
            updated_at=event_ts,
        )
        session.add(link)
        session.flush()
        _append_change(
            session,
            run.epoch,
            "dms/document-links",
            f"{doc.id}:{tgt_kind}:{tgt_id}",
            "UPSERT",
            event_ts,
        )

    _record_action(session, event, "source", "ISSUE_CREDIT", credit.id)
    return credit.id, []


def _handle_apply_credit(
    session: Session,
    _settings: Settings,
    run: Run,
    event: Event,
    _created_files: list[str],
) -> tuple[str, list[str]]:
    payload = event.payload
    app_id = str(payload["id"])
    credit_id = str(payload["credit_id"])
    invoice_id = str(payload["invoice_id"])
    amount = quantize_money(payload["amount"])
    event_ts = _ensure_utc(event.due_at)
    event_date = event_ts.date()

    credit = session.get(CreditNote, credit_id)
    inv = session.get(Invoice, invoice_id)
    if credit is None or inv is None:
        raise ApiError(422, "FK_VIOLATION", f"Credit application '{app_id}' references missing credit or invoice")
    po = session.get(PurchaseOrder, inv.po_id)
    if po is None or po.supplier_id != credit.supplier_id:
        raise ApiError(422, "SUPPLIER_MISMATCH", f"Credit '{credit_id}' supplier does not match invoice '{invoice_id}'")
    if event_date < credit.issued_on:
        raise ApiError(422, "INVALID_DATE", f"Application date {event_date} precedes credit issue date {credit.issued_on}")
    if amount <= 0:
        raise ApiError(422, "INVALID_AMOUNT", f"Credit application '{app_id}' amount must be positive")
    if session.get(CreditApplication, app_id) is not None:
        raise ApiError(409, "DUPLICATE_CREDIT_APPLICATION", f"Credit application '{app_id}' already exists")

    credit_used = quantize_money(
        session.scalar(
            select(func.coalesce(func.sum(CreditApplication.amount), 0)).where(
                CreditApplication.credit_id == credit_id
            )
        )
    )
    if credit_used + amount > credit.amount:
        raise ApiError(
            422,
            "CREDIT_OVERAPPLICATION",
            f"Applying {amount} exceeds remaining balance on credit '{credit_id}'",
        )

    inv_paid = quantize_money(
        session.scalar(
            select(func.coalesce(func.sum(PaymentApplication.amount), 0)).where(
                PaymentApplication.invoice_id == invoice_id
            )
        )
    )
    inv_credited = quantize_money(
        session.scalar(
            select(func.coalesce(func.sum(CreditApplication.amount), 0)).where(
                CreditApplication.invoice_id == invoice_id
            )
        )
    )
    if inv_paid + inv_credited + amount > inv.total:
        raise ApiError(
            422,
            "INVOICE_OVERAPPLICATION",
            f"Applying {amount} exceeds remaining balance on invoice '{invoice_id}'",
        )

    app_row = CreditApplication(
        id=app_id,
        credit_id=credit_id,
        invoice_id=invoice_id,
        applied_on=event_date,
        amount=amount,
        updated_at=event_ts,
    )
    session.add(app_row)
    session.flush()
    _append_change(session, run.epoch, "erp/credit-applications", app_row.id, "UPSERT", event_ts)
    _record_action(session, event, "source", "APPLY_CREDIT", app_row.id)
    return app_row.id, []


HANDLERS = {
    "CREATE_INVOICE": _handle_create_invoice,
    "GENERATE_INVOICE_EMAIL": _handle_generate_invoice_email,
    "ACCEPT_REPLACEMENT": _handle_accept_replacement,
    "ADD_SERVICE_APPROVALS": _handle_add_service_approvals,
    "CREATE_APPROVED_CLAIM": _handle_create_approved_claim,
    "AGREE_SETTLEMENT": _handle_agree_settlement,
    "ISSUE_CREDIT": _handle_issue_credit,
    "APPLY_CREDIT": _handle_apply_credit,
}


def _execute_event_locked(
    session: Session,
    settings: Settings,
    run: Run,
    event: Event,
) -> dict[str, Any]:
    """Execute one due event inside a locked transaction; idempotent if SUCCEEDED."""
    if event.status == "SUCCEEDED":
        last_action = session.scalar(
            select(EventAction).where(EventAction.event_id == event.id).order_by(EventAction.id.asc())
        )
        return {
            "event_key": event.event_key,
            "event_type": event.event_type,
            "due_at": fmt_dt(event.due_at),
            "status": "SUCCEEDED",
            "idempotent_replay": True,
            "result_id": last_action.result_id if last_action else None,
            "enqueued": [],
        }

    if event.status == "CANCELLED":
        raise ApiError(409, "EVENT_CANCELLED", f"Event '{event.event_key}' is cancelled")
    if event.attempts >= MAX_EVENT_ATTEMPTS and event.status == "FAILED":
        raise ApiError(
            409,
            "MAX_RETRIES_EXCEEDED",
            f"Event '{event.event_key}' exceeded maximum retries ({MAX_EVENT_ATTEMPTS})",
        )

    handler = HANDLERS.get(event.event_type)
    if handler is None:
        raise ApiError(
            422,
            "UNSUPPORTED_EVENT_TYPE",
            f"Event type '{event.event_type}' is not supported in this stage",
        )

    event.attempts += 1
    event.status = "RUNNING"
    event.lease_until = datetime.now(timezone.utc) + timedelta(minutes=2)
    session.flush()

    created_files: list[str] = []
    # Use a SAVEPOINT so a failed handler rolls back all domain mutations cleanly
    # while keeping the incremented attempt count and FAILED error state.
    nested = session.begin_nested()
    try:
        result_id, enqueued = handler(session, settings, run, event, created_files)
        nested.commit()
    except Exception as exc:
        nested.rollback()
        _cleanup_created_files(settings.storage_root, created_files)
        event.status = "FAILED"
        event.lease_until = None
        event.last_error = str(exc)[:500]
        session.commit()
        if isinstance(exc, ApiError):
            raise
        raise ApiError(500, "EVENT_EXECUTION_FAILED", f"Event '{event.event_key}' failed: {exc}") from exc

    event.status = "SUCCEEDED"
    event.lease_until = None
    event.last_error = None
    event.executed_at = _ensure_utc(event.due_at)
    session.flush()

    return {
        "event_key": event.event_key,
        "event_type": event.event_type,
        "due_at": fmt_dt(event.due_at),
        "status": "SUCCEEDED",
        "idempotent_replay": False,
        "result_id": result_id,
        "enqueued": enqueued,
    }


def serialize_event(ev: Event) -> dict[str, Any]:
    return {
        "id": ev.id,
        "run_id": ev.run_id,
        "event_key": ev.event_key,
        "event_type": ev.event_type,
        "due_at": fmt_dt(ev.due_at),
        "config_id": ev.config_id,
        "payload": ev.payload,
        "status": ev.status,
        "attempts": ev.attempts,
        "last_error": ev.last_error,
        "created_at": fmt_dt(ev.created_at),
        "executed_at": fmt_dt(ev.executed_at),
    }


def list_events_payload(session: Session, status_filter: str | None = None) -> dict[str, Any]:
    run = get_current_run(session)
    if run is None:
        return {
            "epoch": get_latest_epoch(session),
            "business_time": None,
            "run_status": "EMPTY",
            "events": [],
            "event_rules": [],
        }

    stmt = select(Event).where(Event.run_id == run.id)
    if status_filter:
        upper = status_filter.upper()
        if upper not in ("PENDING", "RUNNING", "SUCCEEDED", "FAILED", "CANCELLED"):
            raise ApiError(422, "INVALID_STATUS", f"Unsupported event status filter: {status_filter}")
        stmt = stmt.where(Event.status == upper)

    events = session.scalars(stmt.order_by(Event.due_at.asc(), Event.event_key.asc())).all()
    cfg = session.get(ConfigVersion, run.config_id)
    event_rules = cfg.body.get("event_rules", []) if cfg is not None else []

    return {
        "epoch": run.epoch,
        "business_time": fmt_dt(run.business_time),
        "run_status": run.status,
        "events": [serialize_event(ev) for ev in events],
        "event_rules": event_rules,
    }


def execute_single_event(
    session: Session,
    settings: Settings,
    expected_epoch: int,
    event_key: str,
) -> dict[str, Any]:
    acquire_source_mutator_lock(session)
    run = _require_active_run(session, expected_epoch, allow_paused=True)
    ev = session.scalar(
        select(Event).where(Event.run_id == run.id, Event.event_key == event_key)
    )
    if ev is None:
        raise ApiError(404, "NOT_FOUND", f"Event '{event_key}' not found in active run")
    if ev.status != "SUCCEEDED" and _ensure_utc(ev.due_at) > _ensure_utc(run.business_time):
        raise ApiError(
            409,
            "EVENT_NOT_DUE",
            f"Event '{event_key}' is due at {fmt_dt(ev.due_at)}, after business clock {fmt_dt(run.business_time)}",
        )

    result = _execute_event_locked(session, settings, run, ev)
    session.commit()
    return {
        "epoch": run.epoch,
        "business_time": fmt_dt(run.business_time),
        "execution": result,
    }


def advance_clock(
    session: Session,
    settings: Settings,
    expected_epoch: int,
    target_iso: str,
) -> dict[str, Any]:
    try:
        to_dt = _ensure_utc(datetime.fromisoformat(target_iso.replace("Z", "+00:00")))
    except ValueError as exc:
        raise ApiError(422, "INVALID_TIMESTAMP", f"Invalid ISO-8601 UTC timestamp: {target_iso}") from exc

    acquire_source_mutator_lock(session)
    run = _require_active_run(session, expected_epoch, allow_paused=False)

    current_bt = _ensure_utc(run.business_time)
    if to_dt < current_bt:
        raise ApiError(
            409,
            "NON_MONOTONIC_CLOCK",
            f"Target time {fmt_dt(to_dt)} precedes current business time {fmt_dt(current_bt)}",
        )

    executions: list[dict[str, Any]] = []
    # Re-query chronologically so events enqueued by earlier handlers (e.g. +10 min email)
    # run at their own due_at within the same advance window!
    while True:
        next_ev = session.scalar(
            select(Event)
            .where(
                Event.run_id == run.id,
                Event.status == "PENDING",
                Event.due_at <= to_dt,
            )
            .order_by(Event.due_at.asc(), Event.event_key.asc())
            .limit(1)
        )
        if next_ev is None:
            break
        ev_due = _ensure_utc(next_ev.due_at)
        if ev_due > _ensure_utc(run.business_time):
            run.business_time = ev_due
            session.flush()
        res = _execute_event_locked(session, settings, run, next_ev)
        executions.append(res)

    run.business_time = to_dt
    session.commit()

    return {
        "epoch": run.epoch,
        "business_time": fmt_dt(run.business_time),
        "executions": executions,
    }


def pause_run(session: Session, expected_epoch: int) -> dict[str, Any]:
    acquire_source_mutator_lock(session)
    run = _require_active_run(session, expected_epoch, allow_paused=True)
    run.status = "PAUSED"
    session.commit()
    return {
        "epoch": run.epoch,
        "status": run.status,
        "business_time": fmt_dt(run.business_time),
    }


def resume_run(session: Session, expected_epoch: int) -> dict[str, Any]:
    acquire_source_mutator_lock(session)
    run = _require_active_run(session, expected_epoch, allow_paused=True)
    run.status = "READY"
    session.commit()
    return {
        "epoch": run.epoch,
        "status": run.status,
        "business_time": fmt_dt(run.business_time),
    }
