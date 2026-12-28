"""Native DOCX binder (preserving supplied template protocol) and LibreOffice PDF converter."""

from __future__ import annotations

import copy
import hashlib
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from app.doc_maker.models import DocumentMakerError, LibraryIndex

MARK = re.compile(r"\{\{([a-z0-9_]+)\}\}")

COMMON_SOFFICE_PATHS = [
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    "/usr/bin/soffice",
    "/usr/bin/libreoffice",
]


def _all_paragraphs(doc: Document):
    roots = (
        [doc.element.body]
        + [sec.header._element for sec in doc.sections]
        + [sec.footer._element for sec in doc.sections]
    )
    for root in roots:
        yield from root.iter(qn("w:p"))


def _texts(node):
    return [x for x in node.iter(qn("w:t"))]


def _paragraph_text(p) -> str:
    return "".join(x.text or "" for x in _texts(p))


def _assign(p, token: str, value: str) -> bool:
    marker = "{{" + token + "}}"
    for x in _texts(p):
        if marker in (x.text or ""):
            x.text = x.text.replace(marker, str(value))
            x.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            return True
    return False


def _plain(value: Any) -> str:
    if isinstance(value, (list, dict, tuple)):
        raise DocumentMakerError("RENDER_NON_SCALAR", f"Expected scalar value, got {type(value).__name__}")
    if value is None:
        return ""
    text = str(value)
    if "{{" in text or "}}" in text or "\n" in text or "\r" in text:
        raise DocumentMakerError("RENDER_UNSAFE_SCALAR", f"Scalar contains forbidden marker or newline: {text[:80]!r}")
    return text


def _ensure_keep_with_next(p_el) -> None:
    ppr = p_el.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr")
        p_el.insert(0, ppr)
    if ppr.find(qn("w:keepNext")) is None:
        ppr.append(OxmlElement("w:keepNext"))


def _ensure_table_header_and_no_split(tr_el, is_header: bool) -> None:
    trpr = tr_el.find(qn("w:trPr"))
    if trpr is None:
        trpr = OxmlElement("w:trPr")
        tr_el.insert(0, trpr)
    if trpr.find(qn("w:cantSplit")) is None:
        trpr.append(OxmlElement("w:cantSplit"))
    if is_header and trpr.find(qn("w:tblHeader")) is None:
        trpr.append(OxmlElement("w:tblHeader"))


def _ensure_prose_spacing(p_el) -> None:
    ppr = p_el.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr")
        p_el.insert(0, ppr)
    spacing = ppr.find(qn("w:spacing"))
    if spacing is None:
        spacing = OxmlElement("w:spacing")
        ppr.append(spacing)
    spacing.set(qn("w:after"), "100")
    spacing.set(qn("w:line"), "260")
    spacing.set(qn("w:lineRule"), "auto")


def render_docx(
    template_id: str,
    payload: dict[str, Any],
    out_path: Path,
    libs: LibraryIndex,
) -> tuple[Path, str, int]:
    """Render a native DOCX using the supplied template library's marker/section/table protocol.

    Improves pagination with keep_with_next on headings, cantSplit on table rows,
    tblHeader on repeating table header rows, and readable paragraph spacing.
    Returns (docx_path, sha256_hex, word_count).
    """
    meta = libs.templates_by_id.get(template_id)
    if meta is None:
        raise DocumentMakerError("RENDER_UNKNOWN_TEMPLATE", f"Template '{template_id}' not found in catalog")

    src = libs.template_root / meta["path"]
    doc = Document(src)

    values = payload.get("fields", {})
    sections = payload.get("sections", {})
    rdata = payload.get("tables", {})

    field_names = {x["data_key"] for x in meta["fields"].values()}
    section_names = {x["data_key"] for x in meta["sections"]}
    table_names = {x["data_key"] for x in meta["tables"]}

    for actual, allowed, group in ((values, field_names, "fields"), (sections, section_names, "sections"), (rdata, table_names, "tables")):
        extra = set(actual) - allowed
        if extra:
            raise DocumentMakerError("RENDER_UNKNOWN_KEYS", f"Unknown {group} for {template_id}: {sorted(extra)}")

    # 1. Replace scalar fields
    for token, field in meta["fields"].items():
        val = _plain(values.get(field["data_key"]))
        if not val and not field["optional"]:
            raise DocumentMakerError("RENDER_MISSING_FIELD", f"Missing required field '{field['data_key']}' for {template_id}")
        if not any(_assign(p, token, val) for p in _all_paragraphs(doc)):
            raise DocumentMakerError("RENDER_MISSING_ANCHOR", f"Missing field anchor '{{{{{token}}}}}' in {template_id}")

    # 2. Expand sections & renumber contract sections cleanly
    body = doc.element.body
    kept = 0
    for s in meta["sections"]:
        p = next(x for x in body if x.tag == qn("w:p") and _paragraph_text(x) == "{{" + s["token"] + "}}")
        h = p.getprevious()
        paras = sections.get(s["data_key"], [])
        if isinstance(paras, str):
            paras = [paras]
        paras = [_plain(x) for x in paras if x]
        if not paras:
            if not s["optional"]:
                raise DocumentMakerError("RENDER_MISSING_SECTION", f"Missing required section '{s['data_key']}' for {template_id}")
            body.remove(h)
            body.remove(p)
            continue
        _ensure_keep_with_next(h)
        if s["kind"] == "contract_section":
            kept += 1
            for node in _texts(h):
                if re.match(r"^\d+\. ", node.text or ""):
                    node.text = re.sub(r"^\d+\. ", f"{kept}. ", node.text)
        prototype = copy.deepcopy(p)

        def _render_para(node, val: str) -> None:
            _assign(node, s["token"], val)
            for rpr in node.iter(qn("w:rPr")):
                for child in list(rpr):
                    if child.tag in (qn("w:color"), qn("w:i")):
                        rpr.remove(child)
            _ensure_prose_spacing(node)

        _render_para(p, paras[0])
        prev = p
        for val in paras[1:]:
            new = copy.deepcopy(prototype)
            _render_para(new, val)
            prev.addnext(new)
            prev = new

    # 3. Clone repeating table rows & set repeat header + cantSplit
    for spec in meta["tables"]:
        table = next(
            t for t in doc.tables if t._tbl.xpath('./w:tblPr/w:tblCaption[@w:val="' + spec["table_id"] + '"]')
        )
        rows = rdata.get(spec["data_key"], [])
        heading = table._tbl.getprevious()
        if not rows:
            if not spec["optional"]:
                raise DocumentMakerError("RENDER_MISSING_TABLE", f"Missing required table '{spec['data_key']}' for {template_id}")
            body.remove(heading)
            body.remove(table._tbl)
            continue
        _ensure_keep_with_next(heading)
        _ensure_table_header_and_no_split(table.rows[0]._tr, is_header=True)
        fields = {c["field"] for c in spec["columns"]}
        proto = copy.deepcopy(table.rows[spec["repeat_row_index"]]._tr)
        table._tbl.remove(table.rows[spec["repeat_row_index"]]._tr)
        for row in rows:
            if set(row) != fields:
                raise DocumentMakerError(
                    "RENDER_TABLE_COLUMN_MISMATCH",
                    f"{spec['data_key']} in {template_id}: expected {sorted(fields)}, got {sorted(set(row))}",
                )
            tr = copy.deepcopy(proto)
            _ensure_table_header_and_no_split(tr, is_header=False)
            table._tbl.append(tr)
            for col in spec["columns"]:
                if not _assign(tr, col["token"], _plain(row[col["field"]])):
                    raise DocumentMakerError("RENDER_MISSING_TABLE_MARKER", f"Missing marker {col['token']} in {template_id}")

    # 4. Also prevent awkward page breaks on static metadata/authorization tables
    for table in doc.tables:
        if table.rows:
            _ensure_table_header_and_no_split(table.rows[0]._tr, is_header=True)
            for r in table.rows[1:]:
                _ensure_table_header_and_no_split(r._tr, is_header=False)

    # 5. Final unresolved marker check
    all_text = "\n".join(_paragraph_text(p) for p in _all_paragraphs(doc))
    unresolved = [m.group(0) for m in MARK.finditer(all_text)]
    if unresolved:
        raise DocumentMakerError("UNRESOLVED_MARKER", f"Unresolved markers in {template_id}: {unresolved[:5]}")

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    sha256 = hashlib.sha256(out.read_bytes()).hexdigest()
    word_count = len(all_text.split())
    return out, sha256, word_count


def find_soffice() -> str | None:
    """Locate LibreOffice soffice executable if installed."""
    env_override = os.environ.get("SOFFICE_PATH")
    if env_override and Path(env_override).is_file():
        return env_override
    found = shutil.which("soffice") or shutil.which("libreoffice")
    if found:
        return found
    for candidate in COMMON_SOFFICE_PATHS:
        if Path(candidate).is_file():
            return candidate
    return None


def convert_docx_to_pdf(docx_path: Path, out_dir: Path | None = None) -> tuple[Path | None, str | None, int | None, str | None]:
    """Convert an exact DOCX file to PDF via LibreOffice headless.

    Returns (pdf_path, pdf_sha256, page_count, warning). Never fabricates a substitute PDF.
    """
    soffice = find_soffice()
    if soffice is None:
        return (
            None,
            None,
            None,
            "Native DOCX-to-PDF conversion unavailable: LibreOffice (soffice) is not installed on this host.",
        )

    import tempfile

    target_dir = Path(out_dir or docx_path.parent)
    target_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lo_profile_") as lo_profile:
        lo_uri = Path(lo_profile).resolve().as_uri()
        cmd = [
            soffice,
            f"-env:UserInstallation={lo_uri}",
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            str(target_dir),
            str(docx_path),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    pdf_path = target_dir / f"{docx_path.stem}.pdf"
    if proc.returncode != 0 or not pdf_path.is_file():
        return (
            None,
            None,
            None,
            f"LibreOffice conversion failed (exit {proc.returncode}): {(proc.stderr or proc.stdout).strip()[:300]}",
        )

    sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    page_count: int | None = None
    try:
        from pypdf import PdfReader

        page_count = len(PdfReader(str(pdf_path)).pages)
    except Exception:
        page_count = None
    return pdf_path, sha, page_count, None
