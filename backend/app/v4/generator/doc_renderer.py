"""Multi-format authentic document renderer for SCC v4 (DOCX, PDF, EML, JSON).

Eliminates raw DB enums, populates full statutory header/tax/payment blocks,
handles US industrial tax exemption certificates, adds bilingual summary headers
for non-English contracts, and supports genuine new-byte DMS replacements.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime
from decimal import Decimal
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from docx import Document as DocxDocument
from docx.shared import Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.v4.generator.master_data import (
    BUYER_TAX_IDS,
    LOCALIZED_CONTRACT_LABELS,
)

D = Decimal

MEDIA_TYPES: dict[str, str] = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
    ".eml": "message/rfc822",
    ".json": "application/json",
}


def _human_status(raw: str) -> str:
    return raw.replace("_", " ").title()


def _fmt_money(amount: Decimal | str | float, currency: str = "") -> str:
    val = Decimal(str(amount))
    s = f"{val:,.2f}"
    return f"{currency} {s}".strip() if currency else s


def render_contract_docx(
    out_path: Path,
    *,
    con_num: str,
    title: str,
    fam: str,
    buyer_name: str,
    buyer_country: str,
    supplier_name: str,
    supplier_country: str,
    currency: str,
    eff_from: date,
    eff_to: date,
    incoterm: str,
    net_days: int,
    retainage_pct: D,
    covered_sites: list[str],
    lines_meta: list[dict[str, Any]],
    rendered_clauses: list[tuple[str, str, str, str]],
    language: str = "en",
    version_label: str = "v1",
    signatory_title: str = "VP Global Procurement",
    amendment_note: str | None = None,
    revision_banner: str | None = None,
) -> tuple[bytes, str]:
    """Render a realistic multinational automotive agreement in DOCX format."""
    doc = DocxDocument()

    h = doc.add_heading(title, level=0)
    for run in h.runs:
        run.font.color.rgb = RGBColor(0x0F, 0x27, 0x44)
    p_sub = doc.add_paragraph()
    r = p_sub.add_run(
        f"Contract Reference: {con_num}   |   Category: {_human_status(fam)}   |   "
        f"Version: {version_label}   |   Currency: {currency}"
    )
    r.bold = True
    r.font.size = Pt(10)
    r.font.color.rgb = RGBColor(0x1D, 0x4E, 0xD8)

    if language in LOCALIZED_CONTRACT_LABELS:
        loc = LOCALIZED_CONTRACT_LABELS[language]
        pl = doc.add_paragraph()
        rl = pl.add_run(f"{loc['banner']}  —  {loc['parties']}")
        rl.italic = True
        rl.font.size = Pt(9.5)
        rl.font.color.rgb = RGBColor(0x33, 0x41, 0x55)

    if revision_banner:
        pr = doc.add_paragraph()
        rr = pr.add_run(revision_banner)
        rr.bold = True
        rr.font.color.rgb = RGBColor(0x99, 0x1B, 0x1B)

    if amendment_note:
        pa = doc.add_paragraph()
        ra = pa.add_run(amendment_note)
        ra.bold = True
        ra.font.color.rgb = RGBColor(0xB4, 0x53, 0x09)

    doc.add_heading("1. Parties & Agreement Summary", level=1)
    tbl = doc.add_table(rows=6, cols=2)
    tbl.style = "Light Grid Accent 1"
    meta_rows = [
        ("Buyer Legal Entity", f"{buyer_name} ({buyer_country}) — {BUYER_TAX_IDS.get(buyer_country, 'Tax Reg On File')}"),
        ("Supplier Legal Entity", f"{supplier_name} ({supplier_country})"),
        ("Effective Period", f"{eff_from.isoformat()} through {eff_to.isoformat()} (exclusive)"),
        ("Settlement Currency", currency),
        ("Delivery / Incoterms", f"{incoterm} (Incoterms 2020)"),
        ("Payment & Retainage", f"Net {net_days} days | Retainage {retainage_pct:.2f}%"),
    ]
    for idx, (k, v) in enumerate(meta_rows):
        tbl.cell(idx, 0).text = k
        tbl.cell(idx, 1).text = v

    doc.add_heading("2. Covered Operating Sites & Scope", level=1)
    doc.add_paragraph(
        "This Agreement governs procurement and service delivery across the following Buyer operating locations: "
        + ", ".join(covered_sites)
        + "."
    )

    doc.add_heading("3. Commercial Line Schedule", level=1)
    ltbl = doc.add_table(rows=1 + len(lines_meta), cols=6)
    ltbl.style = "Light List Accent 1"
    headers = ["Line", "Type", "Description", "UOM", "Pricing Basis", f"Unit Rate ({currency})"]
    for ci, text_val in enumerate(headers):
        ltbl.cell(0, ci).text = text_val
    for ri, lm in enumerate(lines_meta, start=1):
        ltbl.cell(ri, 0).text = str(lm["line_no"])
        ltbl.cell(ri, 1).text = _human_status(lm["line_type"])
        ltbl.cell(ri, 2).text = lm["description"]
        ltbl.cell(ri, 3).text = lm["uom"]
        ltbl.cell(ri, 4).text = _human_status(lm["pricing_method"])
        ltbl.cell(ri, 5).text = f"{Decimal(str(lm['unit_price'])):,.4f}"

    doc.add_heading("4. Applicable Terms & Conditions", level=1)
    for cref, ctype, _ob_key, ctext in rendered_clauses:
        cp = doc.add_paragraph()
        cr = cp.add_run(f"Section {cref} ({_human_status(ctype)}): ")
        cr.bold = True
        cr.font.size = Pt(9.5)
        cp.add_run(ctext).font.size = Pt(9.5)

    doc.add_heading("5. Execution & Signatories", level=1)
    stbl = doc.add_table(rows=3, cols=3)
    stbl.style = "Light Grid"
    for ci, text_val in enumerate(["Party", "Signatory Title", "Status"]):
        stbl.cell(0, ci).text = text_val
    stbl.cell(1, 0).text = buyer_name
    stbl.cell(1, 1).text = signatory_title
    stbl.cell(1, 2).text = f"Executed ({eff_from.isoformat()})"
    stbl.cell(2, 0).text = supplier_name
    stbl.cell(2, 1).text = "Authorized Commercial Director"
    stbl.cell(2, 2).text = f"Executed ({eff_from.isoformat()})"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    data = out_path.read_bytes()
    return data, hashlib.sha256(data).hexdigest()


def render_contract_pdf(
    out_path: Path,
    *,
    con_num: str,
    title: str,
    fam: str,
    buyer_name: str,
    buyer_country: str,
    supplier_name: str,
    supplier_country: str,
    currency: str,
    eff_from: date,
    eff_to: date,
    incoterm: str,
    net_days: int,
    retainage_pct: D,
    covered_sites: list[str],
    lines_meta: list[dict[str, Any]],
    rendered_clauses: list[tuple[str, str, str, str]],
    language: str = "en",
    version_label: str = "v1",
    signatory_title: str = "VP Global Procurement",
    amendment_note: str | None = None,
    revision_banner: str | None = None,
) -> tuple[bytes, str]:
    """Render a crisp, print-ready contract or amendment PDF via ReportLab."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle", parent=styles["Heading1"], fontSize=15, textColor=colors.HexColor("#0F2744"), spaceAfter=4
    )
    sub_style = ParagraphStyle(
        "DocSub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#1D4ED8"), spaceAfter=10
    )
    h2_style = ParagraphStyle(
        "H2", parent=styles["Heading2"], fontSize=11, textColor=colors.HexColor("#0F2744"), spaceBefore=10, spaceAfter=4
    )
    body_style = ParagraphStyle("Body", parent=styles["Normal"], fontSize=8.5, leading=11.5)
    warn_style = ParagraphStyle("Warn", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#991B1B"), spaceAfter=6)

    story: list[Any] = [
        Paragraph(title, title_style),
        Paragraph(
            f"Contract Ref: <b>{con_num}</b> &nbsp;|&nbsp; Family: {_human_status(fam)} &nbsp;|&nbsp; "
            f"Version: {version_label} &nbsp;|&nbsp; Currency: {currency}",
            sub_style,
        ),
    ]
    if language in LOCALIZED_CONTRACT_LABELS:
        story.append(Paragraph(f"<i>{LOCALIZED_CONTRACT_LABELS[language]['banner']}</i>", body_style))
        story.append(Spacer(1, 4))
    if revision_banner:
        story.append(Paragraph(f"<b>{revision_banner}</b>", warn_style))
    if amendment_note:
        story.append(Paragraph(f"<b>{amendment_note}</b>", warn_style))

    story.append(Paragraph("1. Parties & Key Commercial Terms", h2_style))
    meta_data = [
        ["Buyer Legal Entity", f"{buyer_name} ({buyer_country}) · {BUYER_TAX_IDS.get(buyer_country, '')}"],
        ["Supplier Legal Entity", f"{supplier_name} ({supplier_country})"],
        ["Effective Window", f"{eff_from.isoformat()} to {eff_to.isoformat()} (exclusive end)"],
        ["Delivery Terms", f"{incoterm} (Incoterms 2020)"],
        ["Payment Terms", f"Net {net_days} days  |  Retainage: {retainage_pct:.2f}%"],
        ["Covered Sites", ", ".join(covered_sites)],
    ]
    t = Table(meta_data, colWidths=[1.8 * inch, 5.0 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)

    story.append(Paragraph("2. Commercial Line Schedule", h2_style))
    rows = [["Line", "Type", "Description", "UOM", "Pricing", f"Rate ({currency})"]]
    for lm in lines_meta:
        rows.append([
            str(lm["line_no"]),
            _human_status(lm["line_type"]),
            lm["description"],
            lm["uom"],
            _human_status(lm["pricing_method"]),
            f"{Decimal(str(lm['unit_price'])):,.4f}",
        ])
    lt = Table(rows, colWidths=[0.45 * inch, 0.95 * inch, 2.55 * inch, 0.55 * inch, 1.0 * inch, 1.3 * inch])
    lt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2744")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(lt)

    story.append(Paragraph("3. Standard Clauses & Obligations", h2_style))
    for cref, ctype, _ob_key, ctext in rendered_clauses:
        story.append(Paragraph(f"<b>Section {cref} — {_human_status(ctype)}:</b> {ctext}", body_style))
        story.append(Spacer(1, 3))

    story.append(Paragraph("4. Execution Block", h2_style))
    sig = Table([
        ["Party", "Authorized Signatory", "Execution Date"],
        [buyer_name, signatory_title, eff_from.isoformat()],
        [supplier_name, "Commercial Director", eff_from.isoformat()],
    ], colWidths=[2.7 * inch, 2.5 * inch, 1.6 * inch])
    sig.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#94A3B8")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(sig)

    pdf = SimpleDocTemplate(
        str(out_path),
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"{con_num} — {title}",
    )
    pdf.build(story)
    data = out_path.read_bytes()
    return data, hashlib.sha256(data).hexdigest()


def render_invoice_pdf(
    out_path: Path,
    *,
    invoice_no: str,
    invoice_date: date,
    due_date: date,
    po_number: str,
    receipt_or_se_ref: str,
    supplier_name: str,
    supplier_country: str,
    supplier_tax_id: str,
    buyer_name: str,
    buyer_country: str,
    ship_to_site: str,
    currency: str,
    net_days: int,
    status: str,
    lines: list[dict[str, Any]],
    subtotal: D,
    tax_code: str,
    tax_rate: D,
    tax_amount: D,
    exemption_note: str,
    total: D,
) -> tuple[bytes, str]:
    """Render a complete commercial tax invoice PDF with zero blank fields or raw enums."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    story: list[Any] = [
        Paragraph(f"<b>TAX INVOICE</b> &nbsp;&nbsp; {invoice_no}", ParagraphStyle("ITitle", parent=styles["Heading1"], fontSize=16, textColor=colors.HexColor("#0F2744"))),
        Paragraph(f"Status: {_human_status(status)} &nbsp;|&nbsp; Currency: {currency} &nbsp;|&nbsp; Terms: Net {net_days} Days", ParagraphStyle("ISub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=10)),
    ]

    parties = Table([
        ["SUPPLIER (FROM)", "BUYER BILL-TO", "SHIP-TO / SERVICE SITE"],
        [
            f"{supplier_name}\nCountry: {supplier_country}\nTax ID: {supplier_tax_id}",
            f"{buyer_name}\nCountry: {buyer_country}\n{BUYER_TAX_IDS.get(buyer_country, '')}",
            f"{ship_to_site}\nPO Ref: {po_number}\nReceipt/SES: {receipt_or_se_ref}",
        ],
    ], colWidths=[2.3 * inch, 2.3 * inch, 2.2 * inch])
    parties.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2744")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(parties)
    story.append(Spacer(1, 8))

    inv_meta = Table([
        ["Invoice Number", invoice_no, "Invoice Date", invoice_date.isoformat()],
        ["Payment Terms", f"Net {net_days} Days", "Due Date", due_date.isoformat()],
    ], colWidths=[1.3 * inch, 2.1 * inch, 1.3 * inch, 2.1 * inch])
    inv_meta.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
        ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#F1F5F9")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(inv_meta)
    story.append(Spacer(1, 10))

    lrows = [["#", "Description", "HS / Code", "Qty", "Unit Price", "Net Amount"]]
    for ln in lines:
        lrows.append([
            str(ln["line_no"]),
            ln["description"],
            ln.get("hs_code", "—"),
            f"{Decimal(str(ln['quantity'])):,.2f}",
            f"{Decimal(str(ln['unit_price'])):,.4f}",
            _fmt_money(ln["net_amount"]),
        ])
    lt = Table(lrows, colWidths=[0.35 * inch, 2.55 * inch, 1.0 * inch, 0.75 * inch, 1.0 * inch, 1.15 * inch])
    lt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(lt)
    story.append(Spacer(1, 10))

    totals = Table([
        ["Subtotal", _fmt_money(subtotal, currency)],
        [f"Tax ({tax_code}, {tax_rate * 100:.2f}%)", _fmt_money(tax_amount, currency)],
        ["Grand Total", _fmt_money(total, currency)],
    ], colWidths=[5.1 * inch, 1.7 * inch])
    totals.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"),
        ("BACKGROUND", (0, 2), (-1, 2), colors.HexColor("#F1F5F9")),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(totals)
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"<i>Tax Treatment: {exemption_note}</i>", ParagraphStyle("TaxN", parent=styles["Normal"], fontSize=7.8, textColor=colors.HexColor("#475569"))))

    pdf = SimpleDocTemplate(
        str(out_path),
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=f"Invoice {invoice_no}",
    )
    pdf.build(story)
    data = out_path.read_bytes()
    return data, hashlib.sha256(data).hexdigest()


def render_eml_file(
    out_path: Path,
    *,
    message_key: str,
    subject: str,
    sender: str,
    recipients: list[str],
    sent_at: datetime,
    body_text: str,
) -> tuple[bytes, str]:
    """Write a standards-compliant RFC-822 .eml file."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    msg = EmailMessage()
    msg["Message-ID"] = f"<{message_key}@apexmail.example>"
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg["Date"] = sent_at.strftime("%a, %d %b %Y %H:%M:%S +0000")
    msg.set_content(body_text)
    raw = bytes(msg)
    out_path.write_bytes(raw)
    return raw, hashlib.sha256(raw).hexdigest()


def render_json_payload(out_path: Path, payload: dict[str, Any]) -> tuple[bytes, str]:
    """Write a deterministic structured JSON source-feed document."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    out_path.write_bytes(raw)
    return raw, hashlib.sha256(raw).hexdigest()
