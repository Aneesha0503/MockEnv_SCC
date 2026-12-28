"""SQLAlchemy 2.0 ORM models mirroring scc-handoff/schema/001_core.sql and 002_goods.sql."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


# ---------------------------------------------------------------------------
# reference schema
# ---------------------------------------------------------------------------


class Plant(Base):
    __tablename__ = "plants"
    __table_args__ = {"schema": "reference"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    code: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Item(Base):
    __tablename__ = "items"
    __table_args__ = {"schema": "reference"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    uom: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


# ---------------------------------------------------------------------------
# erp schema (core + goods)
# ---------------------------------------------------------------------------


class Supplier(Base):
    __tablename__ = "suppliers"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    supplier_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.suppliers.id"), nullable=False)
    plant_id: Mapped[str] = mapped_column(Text, ForeignKey("reference.plants.id"), nullable=False)
    cited_version_id: Mapped[str] = mapped_column(Text, ForeignKey("clm.contract_versions.id"), nullable=False)
    ordered_on: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class PoLine(Base):
    __tablename__ = "po_lines"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    po_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.purchase_orders.id"), nullable=False)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False)
    item_id: Mapped[str] = mapped_column(Text, ForeignKey("reference.items.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    uom: Mapped[str] = mapped_column(Text, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    due_on: Mapped[date] = mapped_column(Date, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Receipt(Base):
    __tablename__ = "receipts"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    po_line_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.po_lines.id"), nullable=False)
    received_on: Mapped[date] = mapped_column(Date, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Invoice(Base):
    __tablename__ = "invoices"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    po_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.purchase_orders.id"), nullable=False)
    invoice_no: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    invoice_on: Mapped[date] = mapped_column(Date, nullable=False)
    received_on: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    submission_channel: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class InvoiceLine(Base):
    __tablename__ = "invoice_lines"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    invoice_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.invoices.id"), nullable=False)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False)
    po_line_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.po_lines.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    service_entry_id: Mapped[str | None] = mapped_column(Text, ForeignKey("erp.service_entries.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class InvoiceHold(Base):
    __tablename__ = "invoice_holds"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    invoice_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.invoices.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    placed_on: Mapped[date] = mapped_column(Date, nullable=False)
    released_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    supplier_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.suppliers.id"), nullable=False)
    paid_on: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class PaymentApplication(Base):
    __tablename__ = "payment_applications"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    payment_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.payments.id"), nullable=False)
    invoice_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.invoices.id"), nullable=False)
    applied_on: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


# ---------------------------------------------------------------------------
# clm schema
# ---------------------------------------------------------------------------


class Contract(Base):
    __tablename__ = "contracts"
    __table_args__ = {"schema": "clm"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    supplier_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.suppliers.id"), nullable=False)
    plant_id: Mapped[str] = mapped_column(Text, ForeignKey("reference.plants.id"), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    ends_on: Mapped[date] = mapped_column(Date, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ContractVersion(Base):
    __tablename__ = "contract_versions"
    __table_args__ = {"schema": "clm"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    contract_id: Mapped[str] = mapped_column(Text, ForeignKey("clm.contracts.id"), nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    executed_on: Mapped[date] = mapped_column(Date, nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    predecessor_id: Mapped[str | None] = mapped_column(Text, ForeignKey("clm.contract_versions.id"), nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


# ---------------------------------------------------------------------------
# qms schema
# ---------------------------------------------------------------------------


class Inspection(Base):
    __tablename__ = "inspections"
    __table_args__ = {"schema": "qms"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    receipt_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.receipts.id"), nullable=False, unique=True)
    inspected_on: Mapped[date] = mapped_column(Date, nullable=False)
    inspected_quantity: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    accepted_quantity: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    rejected_quantity: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    sample_quantity: Mapped[Decimal | None] = mapped_column(Numeric(20, 4), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    approved_by: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ReplacementRequest(Base):
    __tablename__ = "replacement_requests"
    __table_args__ = {"schema": "qms"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    inspection_id: Mapped[str] = mapped_column(Text, ForeignKey("qms.inspections.id"), nullable=False, unique=True)
    notice_on: Mapped[date] = mapped_column(Date, nullable=False)
    due_on: Mapped[date] = mapped_column(Date, nullable=False)
    requested_quantity: Mapped[Decimal] = mapped_column(Numeric(20, 4), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ReplacementReceipt(Base):
    __tablename__ = "replacement_receipts"
    __table_args__ = {"schema": "qms"}

    request_id: Mapped[str] = mapped_column(Text, ForeignKey("qms.replacement_requests.id"), nullable=False)
    receipt_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.receipts.id"), primary_key=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


# ---------------------------------------------------------------------------
# dms schema
# ---------------------------------------------------------------------------


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = {"schema": "dms"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    logical_key: Mapped[str] = mapped_column(Text, nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    document_type: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    media_type: Mapped[str] = mapped_column(Text, nullable=False)
    relative_path: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    sha256: Mapped[str] = mapped_column(Text, nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    issued_on: Mapped[date] = mapped_column(Date, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class DocumentLink(Base):
    __tablename__ = "document_links"
    __table_args__ = {"schema": "dms"}

    document_id: Mapped[str] = mapped_column(Text, ForeignKey("dms.documents.id"), primary_key=True)
    target_kind: Mapped[str] = mapped_column(Text, primary_key=True)
    target_id: Mapped[str] = mapped_column(Text, primary_key=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Email(Base):
    __tablename__ = "emails"
    __table_args__ = {"schema": "dms"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    document_id: Mapped[str] = mapped_column(Text, ForeignKey("dms.documents.id"), nullable=False, unique=True)
    sender: Mapped[str] = mapped_column(Text, nullable=False)
    recipient: Mapped[str] = mapped_column(Text, nullable=False)
    subject: Mapped[str] = mapped_column(Text, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_event_id: Mapped[str | None] = mapped_column(Text, ForeignKey("control.events.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class EmailAttachment(Base):
    __tablename__ = "email_attachments"
    __table_args__ = {"schema": "dms"}

    email_id: Mapped[str] = mapped_column(Text, ForeignKey("dms.emails.id"), primary_key=True)
    document_id: Mapped[str] = mapped_column(Text, ForeignKey("dms.documents.id"), primary_key=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


# ---------------------------------------------------------------------------
# control schema (private — never exposed via source APIs)
# ---------------------------------------------------------------------------


class ConfigVersion(Base):
    __tablename__ = "config_versions"
    __table_args__ = {"schema": "control"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    body: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class TemplateVersion(Base):
    __tablename__ = "template_versions"
    __table_args__ = {"schema": "control"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    template_key: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Run(Base):
    __tablename__ = "runs"
    __table_args__ = {"schema": "control"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    epoch: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    config_id: Mapped[str] = mapped_column(Text, ForeignKey("control.config_versions.id"), nullable=False)
    seed: Mapped[int] = mapped_column(BigInteger, nullable=False)
    business_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ContractFact(Base):
    __tablename__ = "contract_facts"
    __table_args__ = {"schema": "control"}

    version_id: Mapped[str] = mapped_column(Text, ForeignKey("clm.contract_versions.id"), primary_key=True)
    template_version_id: Mapped[str] = mapped_column(Text, ForeignKey("control.template_versions.id"), nullable=False)
    facts: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    facts_sha256: Mapped[str] = mapped_column(Text, nullable=False)


class SourceChange(Base):
    __tablename__ = "source_changes"
    __table_args__ = {"schema": "control"}

    sequence: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    epoch: Mapped[int] = mapped_column(Integer, nullable=False)
    resource: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[str] = mapped_column(Text, nullable=False)
    operation: Mapped[str] = mapped_column(Text, nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Event(Base):
    __tablename__ = "events"
    __table_args__ = {"schema": "control"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    run_id: Mapped[str] = mapped_column(Text, ForeignKey("control.runs.id"), nullable=False)
    event_key: Mapped[str] = mapped_column(Text, nullable=False)
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    config_id: Mapped[str] = mapped_column(Text, ForeignKey("control.config_versions.id"), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EventAction(Base):
    __tablename__ = "event_actions"
    __table_args__ = {"schema": "control"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    event_id: Mapped[str] = mapped_column(Text, ForeignKey("control.events.id"), nullable=False)
    rule_key: Mapped[str] = mapped_column(Text, nullable=False)
    config_id: Mapped[str] = mapped_column(Text, ForeignKey("control.config_versions.id"), nullable=False)
    action_type: Mapped[str] = mapped_column(Text, nullable=False)
    result_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)


# ---------------------------------------------------------------------------
# eam schema (Stage 03)
# ---------------------------------------------------------------------------


class Asset(Base):
    __tablename__ = "assets"
    __table_args__ = {"schema": "eam"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    plant_id: Mapped[str] = mapped_column(Text, ForeignKey("reference.plants.id"), nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    commissioned_on: Mapped[date] = mapped_column(Date, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class WorkOrder(Base):
    __tablename__ = "work_orders"
    __table_args__ = {"schema": "eam"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    asset_id: Mapped[str] = mapped_column(Text, ForeignKey("eam.assets.id"), nullable=False)
    po_line_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.po_lines.id"), nullable=False)
    opened_on: Mapped[date] = mapped_column(Date, nullable=False)
    closed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Completion(Base):
    __tablename__ = "completions"
    __table_args__ = {"schema": "eam"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    work_order_id: Mapped[str] = mapped_column(Text, ForeignKey("eam.work_orders.id"), nullable=False)
    completed_on: Mapped[date] = mapped_column(Date, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    accepted_by: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


# ---------------------------------------------------------------------------
# wfm schema (Stage 03)
# ---------------------------------------------------------------------------


class Resource(Base):
    __tablename__ = "resources"
    __table_args__ = {"schema": "wfm"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    supplier_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.suppliers.id"), nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = {"schema": "wfm"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    resource_id: Mapped[str] = mapped_column(Text, ForeignKey("wfm.resources.id"), nullable=False)
    work_order_id: Mapped[str] = mapped_column(Text, ForeignKey("eam.work_orders.id"), nullable=False)
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    ends_on: Mapped[date] = mapped_column(Date, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class TimeEntry(Base):
    __tablename__ = "time_entries"
    __table_args__ = {"schema": "wfm"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    assignment_id: Mapped[str] = mapped_column(Text, ForeignKey("wfm.assignments.id"), nullable=False)
    work_on: Mapped[date] = mapped_column(Date, nullable=False)
    hours: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    work_kind: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class TimeApproval(Base):
    __tablename__ = "time_approvals"
    __table_args__ = {"schema": "wfm"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    time_entry_id: Mapped[str] = mapped_column(Text, ForeignKey("wfm.time_entries.id"), nullable=False, unique=True)
    approved_hours: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    approved_on: Mapped[date] = mapped_column(Date, nullable=False)
    approved_by: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


# ---------------------------------------------------------------------------
# erp.service_entries (Stage 03)
# ---------------------------------------------------------------------------


class ServiceEntry(Base):
    __tablename__ = "service_entries"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    po_line_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.po_lines.id"), nullable=False)
    completion_id: Mapped[str] = mapped_column(Text, ForeignKey("eam.completions.id"), nullable=False)
    accepted_hours: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    accepted_on: Mapped[date] = mapped_column(Date, nullable=False)
    approved_by: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


# ---------------------------------------------------------------------------
# erp recovery schema tables (Stage 04)
# ---------------------------------------------------------------------------


class Claim(Base):
    __tablename__ = "claims"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    contract_version_id: Mapped[str] = mapped_column(Text, ForeignKey("clm.contract_versions.id"), nullable=False)
    supplier_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.suppliers.id"), nullable=False)
    claim_kind: Mapped[str] = mapped_column(Text, nullable=False)
    period_from: Mapped[date] = mapped_column(Date, nullable=False)
    period_to: Mapped[date] = mapped_column(Date, nullable=False)
    opened_on: Mapped[date] = mapped_column(Date, nullable=False)
    claimed_amount: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    approved_amount: Mapped[Decimal | None] = mapped_column(Numeric(20, 2), nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class SettlementAgreement(Base):
    __tablename__ = "settlement_agreements"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    claim_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.claims.id"), nullable=False)
    agreed_on: Mapped[date] = mapped_column(Date, nullable=False)
    agreed_amount: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class CreditNote(Base):
    __tablename__ = "credit_notes"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    supplier_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.suppliers.id"), nullable=False)
    settlement_id: Mapped[str | None] = mapped_column(Text, ForeignKey("erp.settlement_agreements.id"), nullable=True)
    issued_on: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(Text, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class CreditApplication(Base):
    __tablename__ = "credit_applications"
    __table_args__ = {"schema": "erp"}

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    credit_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.credit_notes.id"), nullable=False)
    invoice_id: Mapped[str] = mapped_column(Text, ForeignKey("erp.invoices.id"), nullable=False)
    applied_on: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(20, 2), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
