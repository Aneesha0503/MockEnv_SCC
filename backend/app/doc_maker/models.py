"""Typed data models for the SCC Document Maker."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any


class DocumentMakerError(Exception):
    """Raised when contractual compatibility, binding, composition, or rendering fails."""

    def __init__(self, code: str, message: str, details: list[dict[str, Any]] | None = None) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.details = details or []


@dataclass(frozen=True)
class PartyInfo:
    party_id: str
    legal_name: str
    address: str
    short_name: str | None = None
    registration_ref: str | None = None
    contact_role: str | None = None
    contact_email: str | None = None


@dataclass(frozen=True)
class SignatoryInfo:
    name: str
    designation: str
    decision_date: str
    status: str = "Approved"


@dataclass(frozen=True)
class SelectedClause:
    clause_instance_id: str
    variant_id: str
    family_id: str
    wording_id: str
    verification_model: str
    scope: str
    section_key: str
    parameters: dict[str, Any]
    rendered_text: str


@dataclass(frozen=True)
class DocumentMetadata:
    doc_id: str
    profile_id: str
    template_id: str
    title: str
    category: str
    revision: str
    issued_on: str
    effective_from: str
    effective_to: str | None
    parent_doc_id: str | None
    approval_status: str
    route_reason: str
    docx_path: str
    pdf_path: str | None
    docx_sha256: str
    pdf_sha256: str | None
    page_count: int | None
    word_count: int
    referenced_records: list[str] = field(default_factory=list)
    selected_clauses: list[SelectedClause] = field(default_factory=list)
    selected_blocks: list[str] = field(default_factory=list)
    bound_parameters: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class PackResult:
    pack_id: str
    pack_type: str
    seed: int
    buyer_id: str
    supplier_id: str
    output_dir: str
    documents: list[DocumentMetadata]
    blocked_documents: list[dict[str, Any]]
    validation_summary: dict[str, Any]
    provenance_path: str


@dataclass(frozen=True)
class EvidenceResult:
    doc_id: str
    profile_id: str
    template_id: str
    event_record_id: str
    docx_path: str
    pdf_path: str | None
    docx_sha256: str
    pdf_sha256: str | None
    page_count: int | None
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ComposedDocument:
    doc_id: str
    profile_id: str
    template_id: str
    title: str
    category: str
    revision: str
    issued_on: str
    effective_from: str
    effective_to: str | None
    parent_doc_id: str | None
    approval_status: str
    route_reason: str
    payload: dict[str, Any]
    selected_clauses: list[SelectedClause]
    selected_blocks: list[str]
    bound_parameters: dict[str, Any]
    referenced_records: list[str]
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class LibraryIndex:
    knowledge_root: Path
    template_root: Path
    templates_by_id: dict[str, dict[str, Any]]
    templates_by_profile: dict[str, list[dict[str, Any]]]
    variants_by_id: dict[str, dict[str, Any]]
    families_by_id: dict[str, dict[str, Any]]
    constraints_by_id: dict[str, dict[str, Any]]
    template_profiles_by_id: dict[str, dict[str, Any]]
    pilot_packs_by_id: dict[str, dict[str, Any]]
    pilot_routes_by_doc: dict[str, dict[str, Any]]
    evidence_relationships: list[dict[str, Any]]
    validation_issues: list[str] = field(default_factory=list)


def parse_iso_date(value: str | date, field_name: str = "date") -> date:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except Exception as exc:
        raise DocumentMakerError("INVALID_DATE", f"Invalid ISO date for '{field_name}': {value!r}") from exc


def to_decimal(value: Any, field_name: str = "value") -> Decimal:
    if value is None or isinstance(value, bool):
        raise DocumentMakerError("INVALID_DECIMAL", f"Missing or invalid decimal for '{field_name}': {value!r}")
    try:
        return Decimal(str(value).replace(",", "").strip())
    except Exception as exc:
        raise DocumentMakerError("INVALID_DECIMAL", f"Cannot parse decimal for '{field_name}': {value!r}") from exc


def format_date_display(value: str | date | None) -> str:
    if value is None or value == "":
        return ""
    d = parse_iso_date(value)
    return d.strftime("%d %b %Y")


def format_money(value: Decimal | str | int) -> str:
    d = to_decimal(value)
    q = d.quantize(Decimal("0.01"))
    return f"{q:,.2f}"
