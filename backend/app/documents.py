"""Template validation, deterministic ReportLab PDF rendering, and safe file storage."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import tempfile
from io import BytesIO
from pathlib import Path
from string import Template
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

from email import policy as email_policy
from email.message import EmailMessage
from email.utils import format_datetime

from app.errors import ApiError

AVAILABLE_TEMPLATES: dict[str, dict[str, Any]] = {
    "supply": {
        "label": "Goods Supply Agreement",
        "stage": 1,
        "file": "supply.txt",
    },
    "amendment": {
        "label": "Contract Price Amendment",
        "stage": 1,
        "file": "amendment.txt",
    },
    "purchase_order": {
        "label": "Purchase Order",
        "stage": 1,
        "file": "purchase_order.txt",
    },
    "inspection": {
        "label": "Quality Inspection Report",
        "stage": 1,
        "file": "inspection.txt",
    },
    "invoice": {
        "label": "Supplier Invoice",
        "stage": 1,
        "file": "invoice.txt",
    },
    "replacement_notice": {
        "label": "Supplier Rejection & Replacement Notice",
        "stage": 2,
        "file": "replacement_notice.txt",
    },
    "invoice_email": {
        "label": "Invoice Submission Email",
        "stage": 2,
        "file": "invoice_email.txt",
    },
    "services": {
        "label": "Plant Maintenance Services Agreement",
        "stage": 3,
        "file": "services.txt",
    },
    "service_completion": {
        "label": "Service Completion Report",
        "stage": 3,
        "file": "service_completion.txt",
    },
    "timesheet": {
        "label": "Approved Timesheet Register",
        "stage": 3,
        "file": "timesheet.txt",
    },
    "service_approval": {
        "label": "Service Exception Approval",
        "stage": 3,
        "file": "service_approval.txt",
    },
    "rebate": {
        "label": "Steel Supply and Volume Rebate Agreement",
        "stage": 4,
        "file": "rebate.txt",
    },
    "credit": {
        "label": "Supplier Credit Note",
        "stage": 4,
        "file": "credit.txt",
    },
}
STAGE_01_TEMPLATES = AVAILABLE_TEMPLATES

_SAFE_KEY_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def validate_template_key(template_key: str) -> None:
    if not _SAFE_KEY_RE.match(template_key):
        raise ApiError(422, "INVALID_TEMPLATE_KEY", f"Invalid template key: {template_key}")


def read_template_file(handoff_dir: Path, filename: str) -> str:
    """Read an allowlisted template file strictly inside scc-handoff/templates."""
    templates_root = (handoff_dir / "templates").resolve()
    if "/" in filename or "\\" in filename or ".." in filename or not filename.endswith(".txt"):
        raise ApiError(422, "INVALID_TEMPLATE_FILE", f"Invalid template filename: {filename}")
    target = (templates_root / filename).resolve()
    try:
        target.relative_to(templates_root)
    except ValueError as exc:
        raise ApiError(422, "PATH_TRAVERSAL", "Template path outside templates directory") from exc
    if not target.is_file():
        raise ApiError(404, "TEMPLATE_NOT_FOUND", f"Template file not found: {filename}")
    return target.read_text(encoding="utf-8")


def extract_placeholders(content: str) -> list[str]:
    """Return sorted unique placeholder names declared via string.Template ($name / ${name})."""
    tpl = Template(content)
    if not tpl.is_valid():
        raise ApiError(422, "INVALID_TEMPLATE", "Template contains malformed placeholder syntax")
    identifiers = tpl.get_identifiers()
    return sorted(dict.fromkeys(identifiers))


def substitute_template(content: str, params: dict[str, Any]) -> str:
    """Strictly validate allowed fields and substitute template placeholders."""
    tpl = Template(content)
    if not tpl.is_valid():
        raise ApiError(422, "INVALID_TEMPLATE", "Template contains malformed placeholder syntax")
    required = set(tpl.get_identifiers())
    provided = set(params.keys())
    unknown = sorted(provided - required)
    if unknown:
        raise ApiError(
            422,
            "UNKNOWN_TEMPLATE_PARAMS",
            "Preview parameters contain undeclared fields",
            [{"path": f"params.{k}", "message": f"Field '{k}' is not declared by this template"} for k in unknown],
        )
    missing = sorted(required - provided)
    if missing:
        raise ApiError(
            422,
            "MISSING_TEMPLATE_PARAMS",
            "Missing required template parameters",
            [{"path": f"params.{k}", "message": f"Field '{k}' is required"} for k in missing],
        )
    str_params = {k: "" if params[k] is None else str(params[k]) for k in required}
    return tpl.substitute(str_params)


def render_pdf(content: str, title: str = "KAW synthetic document") -> bytes:
    """Render deterministic digital PDF bytes with invariant=1 matching reference renderer."""
    out = BytesIO()
    base_styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "KAWTitle",
        parent=base_styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    heading_style = ParagraphStyle(
        "KAWHeading",
        parent=base_styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=8,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "KAWBody",
        parent=base_styles["BodyText"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1e293b"),
    )

    story: list[Any] = []
    for raw_line in content.splitlines():
        line = raw_line.rstrip()
        if not line.strip():
            story.append(Spacer(1, 6))
            continue
        if line.startswith("## "):
            story.append(Paragraph(escape(line[3:]), heading_style))
            story.append(Spacer(1, 2))
        elif line.startswith("# "):
            story.append(Paragraph(escape(line[2:]), title_style))
            story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1"), spaceAfter=6))
        else:
            story.append(Paragraph(escape(line), body_style))
            story.append(Spacer(1, 3))

    def draw_chrome(canvas: Any, doc: Any) -> None:
        canvas.saveState()
        # Subtle top accent bar
        canvas.setFillColor(colors.HexColor("#1e3a8a"))
        canvas.rect(0, A4[1] - 8, A4[0], 8, stroke=0, fill=1)
        # Footer
        canvas.setStrokeColor(colors.HexColor("#e2e8f0"))
        canvas.line(36, 36, A4[0] - 36, 36)
        canvas.setFillColor(colors.HexColor("#475569"))
        canvas.setFont("Helvetica", 7.5)
        canvas.drawString(36, 23, "KAW | SYNTHETIC BUSINESS RECORD - TEST ONLY")
        canvas.drawRightString(A4[0] - 36, 23, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        out,
        pagesize=A4,
        leftMargin=42,
        rightMargin=42,
        topMargin=46,
        bottomMargin=48,
        title=title,
        author="Fictional Kaveri Auto Works",
        invariant=1,
    )
    doc.build(story, onFirstPage=draw_chrome, onLaterPages=draw_chrome)
    return out.getvalue()


def resolve_safe_storage_path(storage_root: Path, relative_path: str) -> Path:
    """Resolve relative_path strictly inside storage_root, rejecting traversal and symlinks."""
    if not relative_path or relative_path.startswith("/") or relative_path.startswith("\\"):
        raise ApiError(400, "INVALID_PATH", "Document path must be relative")
    if ":" in relative_path or ".." in Path(relative_path).parts:
        raise ApiError(400, "PATH_TRAVERSAL", "Invalid path traversal sequence")
    root = storage_root.resolve()
    candidate = (root / relative_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ApiError(403, "PATH_TRAVERSAL", "Resolved document path escapes STORAGE_ROOT") from exc
    return candidate


def write_document_atomic(
    storage_root: Path,
    epoch: int,
    doc_id: str,
    extension: str,
    data: bytes,
) -> tuple[str, str, int]:
    """Stage bytes to temp file under epoch directory, fsync, and atomically rename.

    Returns (relative_path, sha256_hex, size_bytes).
    """
    if not _SAFE_ID_RE.match(doc_id):
        raise ApiError(422, "INVALID_DOCUMENT_ID", f"Unsafe document ID for storage path: {doc_id}")
    if extension not in {"pdf", "eml", "csv"}:
        raise ApiError(422, "INVALID_EXTENSION", f"Unsupported extension: {extension}")

    epoch_dir_name = f"epoch_{epoch}"
    relative_path = f"{epoch_dir_name}/{doc_id}.{extension}"
    target_path = resolve_safe_storage_path(storage_root, relative_path)
    target_path.parent.mkdir(parents=True, exist_ok=True)

    sha256_hex = hashlib.sha256(data).hexdigest()
    tmp_fd, tmp_name = tempfile.mkstemp(prefix=f".{doc_id}_", suffix=".tmp", dir=str(target_path.parent))
    try:
        with os.fdopen(tmp_fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, target_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise

    return relative_path, sha256_hex, len(data)


def read_and_verify_document(storage_root: Path, relative_path: str, expected_sha256: str) -> bytes:
    """Read document bytes strictly inside storage_root and verify SHA-256."""
    path = resolve_safe_storage_path(storage_root, relative_path)
    if not path.is_file():
        raise ApiError(404, "DOCUMENT_FILE_MISSING", "Stored document file is missing")
    data = path.read_bytes()
    actual_hash = hashlib.sha256(data).hexdigest()
    if actual_hash != expected_sha256:
        raise ApiError(
            500,
            "DOCUMENT_CHECKSUM_MISMATCH",
            "Stored document failed SHA-256 integrity verification",
        )
    return data


def verify_document_file(storage_root: Path, relative_path: str, expected_sha256: str) -> tuple[bool, str | None]:
    try:
        read_and_verify_document(storage_root, relative_path, expected_sha256)
        return True, None
    except ApiError as exc:
        return False, exc.message


def render_email(
    body: str,
    sender: str,
    recipient: str,
    subject: str,
    attachment_bytes: bytes,
    attachment_filename: str,
    sent_at: Any,
    message_id: str,
) -> bytes:
    """Render deterministic RFC 5322 EML bytes with exact PDF attachment (zero SMTP)."""
    date_header = format_datetime(sent_at, usegmt=True) if not isinstance(sent_at, str) else sent_at
    for val in (sender, recipient, subject, attachment_filename, date_header, message_id):
        if "\r" in val or "\n" in val:
            raise ApiError(422, "INVALID_EMAIL_HEADER", "Email header contains illegal newline characters")
    msg = EmailMessage(policy=email_policy.SMTP)
    msg["From"] = sender
    msg["To"] = recipient
    msg["Subject"] = subject
    msg["Date"] = date_header
    msg["Message-ID"] = message_id
    msg.set_content(body)
    msg.add_attachment(
        attachment_bytes,
        maintype="application",
        subtype="pdf",
        filename=attachment_filename,
    )
    msg.set_boundary("KAW-" + hashlib.sha256(message_id.encode("utf-8")).hexdigest()[:32])
    return msg.as_bytes()


def remove_epoch_storage(storage_root: Path, epoch: int) -> bool:
    """Safely remove only storage_root/epoch_<N> directory during guarded reset."""
    if epoch <= 0:
        return False
    target = resolve_safe_storage_path(storage_root, f"epoch_{epoch}")
    if target.is_dir():
        shutil.rmtree(target)
        return True
    return False
