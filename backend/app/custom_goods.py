"""Bounded CUSTOM_GOODS single-scenario generator reading persisted contract_facts."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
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
from app.generation import _append_change, collect_source_counts
from app.models import (
    ConfigVersion,
    Contract,
    ContractFact,
    ContractVersion,
    Document,
    DocumentLink,
    Event,
    Inspection,
    Invoice,
    InvoiceLine,
    Item,
    Plant,
    PoLine,
    PurchaseOrder,
    Receipt,
    ReplacementRequest,
    Supplier,
    TemplateVersion,
)
from app.validation import canonical_json_sha256, quantize_money

D = Decimal

CUSTOM_PLANT_META = {
    "PL-01": ("KAW-C01", "Central Assembly Plant", "Chennai (fictional site)"),
    "PL-02": ("KAW-P01", "Powertrain Plant", "Pune (fictional site)"),
}


def _ensure_template_version(
    session: Session,
    handoff_dir: Path,
    template_key: str,
    created_at: datetime,
) -> TemplateVersion:
    existing = session.scalar(
        select(TemplateVersion)
        .where(TemplateVersion.template_key == template_key)
        .order_by(TemplateVersion.version.desc())
    )
    if existing is not None:
        return existing
    content = read_template_file(handoff_dir, f"{template_key}.txt")
    tv = TemplateVersion(
        id=f"TV-{template_key}-1",
        template_key=template_key,
        version=1,
        content=content,
        created_at=created_at,
    )
    session.add(tv)
    session.flush()
    return tv


def _render_and_store_doc(
    session: Session,
    storage_root: Path,
    epoch: int,
    doc_id: str,
    doc_type: str,
    title: str,
    issued_on: date,
    template_version: TemplateVersion,
    params: dict[str, Any],
    targets: list[tuple[str, str]],
    updated_at: datetime,
) -> Document:
    allowed = set(extract_placeholders(template_version.content))
    render_params = {k: v for k, v in params.items() if k in allowed or k != "title"}
    text_body = substitute_template(template_version.content, render_params)
    pdf_bytes = render_pdf(text_body, title=title)
    rel_path, sha256_hex, size_bytes = write_document_atomic(
        storage_root=storage_root,
        epoch=epoch,
        doc_id=doc_id,
        extension="pdf",
        data=pdf_bytes,
    )
    doc = Document(
        id=doc_id,
        logical_key=doc_id,
        version_no=1,
        document_type=doc_type,
        title=title,
        media_type="application/pdf",
        relative_path=rel_path,
        sha256=sha256_hex,
        size_bytes=size_bytes,
        issued_on=issued_on,
        updated_at=updated_at,
    )
    session.add(doc)
    session.flush()
    _append_change(session, epoch, "dms/documents", doc.id, "UPSERT", updated_at)

    for tgt_kind, tgt_id in targets:
        link = DocumentLink(
            document_id=doc.id,
            target_kind=tgt_kind,
            target_id=tgt_id,
            updated_at=updated_at,
        )
        session.add(link)
        session.flush()
        _append_change(
            session,
            epoch,
            "dms/document-links",
            f"{doc.id}:{tgt_kind}:{tgt_id}",
            "UPSERT",
            updated_at,
        )
    return doc


def seed_custom_goods_run(
    session: Session,
    handoff_dir: Path,
    storage_root: Path,
    epoch: int,
    business_time: datetime,
    cfg: ConfigVersion,
) -> dict[str, int]:
    """Generate an isolated CUSTOM_GOODS scenario with independent CUS-E<epoch> IDs (no oracle)."""
    body = cfg.body
    if business_time.tzinfo is None:
        business_time = business_time.replace(tzinfo=timezone.utc)

    plant_id = str(body["plant_id"])
    supplier_id = str(body["supplier_id"])
    qty = D(str(body["quantity"]))
    accepted = D(str(body["accepted_quantity"]))
    rejected = qty - accepted
    contract_price = quantize_money(body["contract_price"])
    po_price = quantize_money(body["po_price"])
    invoice_price = quantize_money(body["invoice_price"])
    replacement_days = int(body["replacement_days"])
    email_enabled = bool(body["email_enabled"])
    email_delay_minutes = int(body["email_delay_minutes"])

    if accepted > qty or accepted < 0 or qty <= 0:
        raise ApiError(422, "INVALID_QUANTITY", "accepted_quantity must be between 0 and quantity")

    p_code, p_name, p_city = CUSTOM_PLANT_META[plant_id]
    plant = Plant(id=plant_id, code=p_code, name=p_name, city=p_city, updated_at=business_time)
    session.add(plant)
    session.flush()
    _append_change(session, epoch, "reference/plants", plant.id, "UPSERT", business_time)

    supplier = Supplier(
        id=supplier_id,
        name="Apex Braking Components",
        category="GOODS",
        email="billing@apex.example",
        active=True,
        updated_at=business_time,
    )
    session.add(supplier)
    session.flush()
    _append_change(session, epoch, "erp/suppliers", supplier.id, "UPSERT", business_time)

    item = Item(id="MAT-001", name="Brake caliper assembly", kind="GOODS", uom="EA", updated_at=business_time)
    session.add(item)
    session.flush()
    _append_change(session, epoch, "reference/items", item.id, "UPSERT", business_time)

    # Ensure templates exist in DB
    tv_supply = _ensure_template_version(session, handoff_dir, "supply", business_time)
    tv_po = _ensure_template_version(session, handoff_dir, "purchase_order", business_time)
    tv_insp = _ensure_template_version(session, handoff_dir, "inspection", business_time)
    tv_inv = _ensure_template_version(session, handoff_dir, "invoice", business_time)
    tv_rr = _ensure_template_version(session, handoff_dir, "replacement_notice", business_time)
    _ensure_template_version(session, handoff_dir, "invoice_email", business_time)

    # Distinct custom IDs so custom runs never collide with canonical fixture IDs
    tag = f"CUS-E{epoch}"
    con_id = f"{tag}-CON-001"
    cv_id = f"{tag}-CV-001"
    po_id = f"{tag}-PO-001"
    po_line_id = f"{po_id}-1"
    gr_id = f"{tag}-GR-001"
    qi_id = f"QI-{gr_id}"
    inv_id = f"{tag}-INV-001"
    inv_line_id = f"{inv_id}-1"

    base_day = business_time.date()
    starts_on = date(base_day.year, 1, 1)
    ends_on = date(base_day.year + 1, 1, 1)
    exec_on = starts_on - timedelta(days=10)
    ordered_on = max(starts_on, base_day - timedelta(days=10))
    due_on = max(ordered_on, base_day - timedelta(days=3))
    received_on = max(ordered_on, base_day - timedelta(days=2))
    invoice_on = max(received_on, base_day)

    contract = Contract(
        id=con_id,
        supplier_id=supplier_id,
        plant_id=plant_id,
        title=f"Custom Supply Agreement ({tag})",
        kind="SUPPLY",
        starts_on=starts_on,
        ends_on=ends_on,
        updated_at=business_time,
    )
    session.add(contract)
    session.flush()
    _append_change(session, epoch, "clm/contracts", contract.id, "UPSERT", business_time)

    cv = ContractVersion(
        id=cv_id,
        contract_id=con_id,
        version_no=1,
        executed_on=exec_on,
        effective_from=starts_on,
        effective_to=ends_on,
        predecessor_id=None,
        status="EXECUTED",
        updated_at=business_time,
    )
    session.add(cv)
    session.flush()
    _append_change(session, epoch, "clm/contract-versions", cv.id, "UPSERT", business_time)

    facts = {
        "item_id": "MAT-001",
        "unit_price": format(contract_price, "f"),
        "uom": "EA",
        "replacement_days": replacement_days,
        "delivery_target": "98%",
        "payment_eligibility": "accepted quantities only",
        "payment_days": 30,
    }
    fact_row = ContractFact(
        version_id=cv_id,
        template_version_id=tv_supply.id,
        facts=facts,
        facts_sha256=canonical_json_sha256(facts),
    )
    session.add(fact_row)
    session.flush()

    # Render contract PDF strictly from persisted contract_facts
    _render_and_store_doc(
        session=session,
        storage_root=storage_root,
        epoch=epoch,
        doc_id=f"DOC-{cv_id}",
        doc_type="SUPPLY",
        title=contract.title,
        issued_on=exec_on,
        template_version=tv_supply,
        params={
            "title": contract.title,
            "date": exec_on.isoformat(),
            "contract_id": con_id,
            "version_id": cv_id,
            "buyer": "Kaveri Auto Works",
            "supplier": supplier.name,
            "effective_from": starts_on.isoformat(),
            "effective_to": ends_on.isoformat(),
            **fact_row.facts,
        },
        targets=[("CONTRACT_VERSION", cv_id)],
        updated_at=business_time,
    )

    po = PurchaseOrder(
        id=po_id,
        supplier_id=supplier_id,
        plant_id=plant_id,
        cited_version_id=cv_id,
        ordered_on=ordered_on,
        currency="INR",
        status="APPROVED",
        updated_at=business_time,
    )
    session.add(po)
    session.flush()
    _append_change(session, epoch, "erp/purchase-orders", po.id, "UPSERT", business_time)

    po_line = PoLine(
        id=po_line_id,
        po_id=po_id,
        line_no=1,
        item_id="MAT-001",
        quantity=qty,
        uom="EA",
        unit_price=po_price,
        due_on=due_on,
        updated_at=business_time,
    )
    session.add(po_line)
    session.flush()
    _append_change(session, epoch, "erp/po-lines", po_line.id, "UPSERT", business_time)

    _render_and_store_doc(
        session=session,
        storage_root=storage_root,
        epoch=epoch,
        doc_id=f"DOC-{po_id}",
        doc_type="PURCHASE_ORDER",
        title=f"Purchase Order {po_id}",
        issued_on=ordered_on,
        template_version=tv_po,
        params={
            "title": f"Purchase Order {po_id}",
            "date": ordered_on.isoformat(),
            "po_id": po_id,
            "supplier_id": supplier_id,
            "version_id": cv_id,
            "item_id": "MAT-001",
            "quantity": format(qty, "f"),
            "uom": "EA",
            "unit_price": format(po_price, "f"),
            "due_on": due_on.isoformat(),
        },
        targets=[("PO", po_id)],
        updated_at=business_time,
    )

    rec = Receipt(id=gr_id, po_line_id=po_line_id, received_on=received_on, quantity=qty, updated_at=business_time)
    session.add(rec)
    session.flush()
    _append_change(session, epoch, "erp/receipts", rec.id, "UPSERT", business_time)

    reason = "Accepted" if rejected == 0 else "Partial rejection (custom run)"
    insp = Inspection(
        id=qi_id,
        receipt_id=gr_id,
        inspected_on=received_on,
        inspected_quantity=qty,
        accepted_quantity=accepted,
        rejected_quantity=rejected,
        sample_quantity=None,
        reason=reason,
        approved_by="Quality Supervisor",
        updated_at=business_time,
    )
    session.add(insp)
    session.flush()
    _append_change(session, epoch, "qms/inspections", insp.id, "UPSERT", business_time)

    _render_and_store_doc(
        session=session,
        storage_root=storage_root,
        epoch=epoch,
        doc_id=f"DOC-{qi_id}",
        doc_type="INSPECTION",
        title=f"Inspection {gr_id}",
        issued_on=received_on,
        template_version=tv_insp,
        params={
            "title": f"Inspection {gr_id}",
            "date": received_on.isoformat(),
            "receipt_id": gr_id,
            "po_line_id": po_line_id,
            "received": format(qty, "f"),
            "accepted": format(accepted, "f"),
            "rejected": format(rejected, "f"),
            "reason": reason,
        },
        targets=[("RECEIPT", gr_id), ("INSPECTION", qi_id)],
        updated_at=business_time,
    )

    if rejected > 0:
        rr_id = f"{tag}-RR-001"
        rr_due = received_on + timedelta(days=replacement_days)
        rr = ReplacementRequest(
            id=rr_id,
            inspection_id=qi_id,
            notice_on=received_on,
            due_on=rr_due,
            requested_quantity=rejected,
            updated_at=business_time,
        )
        session.add(rr)
        session.flush()
        _append_change(session, epoch, "qms/replacement-requests", rr.id, "UPSERT", business_time)

        _render_and_store_doc(
            session=session,
            storage_root=storage_root,
            epoch=epoch,
            doc_id=f"DOC-{rr_id}",
            doc_type="REPLACEMENT_NOTICE",
            title=f"Supplier rejection notice {rr_id}",
            issued_on=received_on,
            template_version=tv_rr,
            params={
                "title": f"Supplier rejection notice {rr_id}",
                "date": received_on.isoformat(),
                "request_id": rr_id,
                "receipt_id": gr_id,
                "quantity": format(rejected, "f"),
                "due_on": rr_due.isoformat(),
                "reason": reason,
            },
            targets=[("REPLACEMENT", rr_id), ("INSPECTION", qi_id)],
            updated_at=business_time,
        )

    channel = "EMAIL" if email_enabled else "PORTAL"
    inv_total = quantize_money(qty * invoice_price)
    inv = Invoice(
        id=inv_id,
        po_id=po_id,
        invoice_no=inv_id,
        invoice_on=invoice_on,
        received_on=invoice_on,
        currency="INR",
        status="APPROVED",
        total=inv_total,
        submission_channel=channel,
        updated_at=business_time,
    )
    session.add(inv)
    session.flush()
    _append_change(session, epoch, "erp/invoices", inv.id, "UPSERT", business_time)

    inv_line = InvoiceLine(
        id=inv_line_id,
        invoice_id=inv_id,
        line_no=1,
        po_line_id=po_line_id,
        quantity=qty,
        unit_price=invoice_price,
        line_total=inv_total,
        updated_at=business_time,
    )
    session.add(inv_line)
    session.flush()
    _append_change(session, epoch, "erp/invoice-lines", inv_line.id, "UPSERT", business_time)

    inv_doc = _render_and_store_doc(
        session=session,
        storage_root=storage_root,
        epoch=epoch,
        doc_id=f"DOC-{inv_id}",
        doc_type="INVOICE",
        title=f"Invoice {inv_id}",
        issued_on=invoice_on,
        template_version=tv_inv,
        params={
            "title": f"Invoice {inv_id}",
            "date": invoice_on.isoformat(),
            "invoice_id": inv_id,
            "po_id": po_id,
            "quantity": format(qty, "f"),
            "unit_price": format(invoice_price, "f"),
            "total": format(inv_total, "f"),
            "channel": channel,
        },
        targets=[("INVOICE", inv_id)],
        updated_at=business_time,
    )

    if email_enabled:
        email_key = f"email-{inv_id.lower()}"
        session.add(
            Event(
                id=f"EVT-E{epoch}-{email_key}",
                run_id=f"RUN-E{epoch:04d}",
                event_key=email_key,
                event_type="GENERATE_INVOICE_EMAIL",
                due_at=business_time + timedelta(minutes=email_delay_minutes),
                config_id=cfg.id,
                payload={
                    "invoice_id": inv.id,
                    "document_id": inv_doc.id,
                    "po_id": po.id,
                    "supplier_id": supplier.id,
                    "total": format(inv_total, "f"),
                    "template_key": "invoice_email",
                    "rule_key": "invoice-email",
                },
                status="PENDING",
                attempts=0,
                created_at=business_time,
            )
        )
        session.flush()

    return collect_source_counts(session)
