"""Comprehensive unit & integration tests for the SCC Document Maker (Design v2)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from docx import Document

from app.doc_maker import (
    DocumentMakerError,
    generate_contract_pack,
    generate_document,
    load_libraries,
    render_evidence,
)
from app.doc_maker.constraints import FORBIDDEN_VISIBLE_TERMS, validate_contract_config

CONFIGS_DIR = Path(__file__).resolve().parents[1] / "app" / "doc_maker" / "configs"


@pytest.fixture(scope="module")
def libs():
    return load_libraries(verify_sha256=False)


def _load_cfg(name: str) -> dict:
    return json.loads((CONFIGS_DIR / name).read_text(encoding="utf-8"))


def _docx_full_text(path: str | Path) -> str:
    d = Document(path)
    parts = [p.text for p in d.paragraphs]
    for tbl in d.tables:
        for row in tbl.rows:
            for cell in row.cells:
                parts.append(cell.text)
    for sec in d.sections:
        for p in sec.header.paragraphs:
            parts.append(p.text)
        for p in sec.footer.paragraphs:
            parts.append(p.text)
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# 1. Library Loading & Integrity
# ---------------------------------------------------------------------------
def test_load_both_libraries_clean(libs):
    assert len(libs.templates_by_id) == 82
    assert len(libs.templates_by_profile) == 51
    assert len(libs.variants_by_id) == 37
    assert sum(1 for v in libs.variants_by_id.values() if v["maturity"] == "pilot") == 15
    assert len(libs.constraints_by_id) == 12
    assert libs.validation_issues == []


# ---------------------------------------------------------------------------
# 2. Goods, Services, Equipment Packs & Hygiene
# ---------------------------------------------------------------------------
def test_goods_pack_generates_substantial_docs_and_isolates_amendment(libs, tmp_path):
    cfg = _load_cfg("pk_goods.json")
    res = generate_contract_pack(cfg, seed=42, out_dir=tmp_path, convert_pdf=False, libs=libs)
    assert res.validation_summary["documents_generated"] == 5
    assert res.validation_summary["documents_blocked"] == 0

    by_id = {d.doc_id: d for d in res.documents}
    assert by_id["G-MSA"].template_id == "G01-C"
    assert by_id["G-QAA"].template_id == "G06-B"
    assert by_id["G-PRICE"].template_id == "C01-B"
    assert by_id["G-AMEND"].template_id == "L01-B"
    assert by_id["G-REBATE"].template_id == "C03-B"

    # Substantive prose checks
    assert by_id["G-MSA"].word_count > 900
    assert by_id["G-QAA"].word_count > 700

    # Original January price schedule MUST NOT contain the July 1 amendment rate
    price_text = _docx_full_text(by_id["G-PRICE"].docx_path)
    assert "2,500.00" in price_text
    assert "2,400.00" not in price_text
    assert "G-AMEND" not in price_text

    # July 1 amendment MUST show prior 2,500.00 and new 2,400.00 on PO_ISSUE_DATE
    amend_text = _docx_full_text(by_id["G-AMEND"].docx_path)
    assert "PR-G1" in amend_text
    assert "2,500.00" in amend_text
    assert "2,400.00" in amend_text
    assert "PO_ISSUE_DATE" in amend_text

    # Zero unresolved markers & zero forbidden internal labels across all docs
    for d in res.documents:
        txt = _docx_full_text(d.docx_path)
        assert "{{" not in txt and "}}" not in txt, f"Unresolved marker in {d.doc_id}"
        assert FORBIDDEN_VISIBLE_TERMS.search(txt) is None, f"Forbidden label in {d.doc_id}"


def test_service_pack_generates_all_five_documents(libs, tmp_path):
    cfg = _load_cfg("pk_service.json")
    res = generate_contract_pack(cfg, seed=42, out_dir=tmp_path, convert_pdf=False, libs=libs)
    assert res.validation_summary["documents_generated"] == 5
    assert res.validation_summary["documents_blocked"] == 0
    routes = {d.doc_id: d.template_id for d in res.documents}
    assert routes == {
        "S-MSA": "S01-B",
        "S-SOW": "S02-B",
        "S-NCAMC": "S05-B",
        "S-RATE": "C02-B",
        "S-SLA": "S03-B",
    }
    sla_text = _docx_full_text(next(d.docx_path for d in res.documents if d.doc_id == "S-SLA"))
    assert "Asia/Kolkata" in sla_text
    assert "CAL-CNC-A" in sla_text
    assert "98.00" in sla_text


def test_equipment_pack_falls_back_from_g05b_to_g05a_without_milestones(libs, tmp_path):
    cfg = _load_cfg("pk_equipment.json")
    res = generate_contract_pack(cfg, seed=42, out_dir=tmp_path, convert_pdf=False, libs=libs)
    assert res.validation_summary["documents_generated"] == 2
    by_id = {d.doc_id: d for d in res.documents}
    assert by_id["W-PURCHASE"].template_id == "G05-A"
    assert "Fallback from G05-B" in by_id["W-PURCHASE"].route_reason
    assert by_id["W-WARRANTY"].template_id == "C05-B"
    # Future commissioning warning must be emitted (issued Jan 2025, commissioned Apr 2025)
    assert any("after document" in w for w in res.validation_summary["global_warnings"])


# ---------------------------------------------------------------------------
# 3. Config-Driven Diversity & 60-Row Multi-Page Schedule
# ---------------------------------------------------------------------------
def test_alternate_supplier_60_row_schedule_without_engine_changes(libs, tmp_path):
    cfg = _load_cfg("pk_goods_alt.json")
    res = generate_contract_pack(cfg, seed=7, out_dir=tmp_path, convert_pdf=False, libs=libs)
    assert res.validation_summary["documents_generated"] == 3
    price_doc = next(d for d in res.documents if d.doc_id == "ALT-PRICE")
    assert len(price_doc.referenced_records) == 60

    d = Document(price_doc.docx_path)
    sched_tbl = next(t for t in d.tables if t._tbl.xpath('./w:tblPr/w:tblCaption[@w:val="t01"]'))
    assert len(sched_tbl.rows) == 61  # 1 repeating header + 60 data rows
    # Confirm repeating header XML flag is present
    hdr_xml = sched_tbl.rows[0]._tr.xml
    assert "tblHeader" in hdr_xml
    assert "cantSplit" in hdr_xml


def test_seed_determinism_and_meaning_preserving_wording_variation(libs, tmp_path):
    cfg = _load_cfg("pk_goods.json")
    r1_a = generate_document("G01", cfg, seed=101, out_dir=tmp_path / "a", convert_pdf=False, libs=libs)
    r1_b = generate_document("G01", cfg, seed=101, out_dir=tmp_path / "b", convert_pdf=False, libs=libs)
    # Same seed -> identical prose and bound parameters
    assert _docx_full_text(r1_a.docx_path) == _docx_full_text(r1_b.docx_path)
    assert r1_a.bound_parameters == r1_b.bound_parameters

    # Different seeds pick compatible wording alternatives while preserving exact facts
    seen_wordings = set()
    for s in range(1, 15):
        rm = generate_document("C01", cfg, seed=s, out_dir=tmp_path / f"s{s}", convert_pdf=False, libs=libs)
        seen_wordings.add(rm.selected_clauses[0].wording_id)
        assert rm.selected_clauses[0].parameters == {"schedule_id": "PS-BRG", "currency": "INR", "price_uom": "EA"}
    assert len(seen_wordings) == 2  # Both GD01-V01-A and GD01-V01-B exercised


# ---------------------------------------------------------------------------
# 4. Negative Guards (SEL01–SEL12, R04, R06, R07, Hygiene)
# ---------------------------------------------------------------------------
def test_rejects_unverified_candidate_and_deferred_variants(libs):
    cfg = _load_cfg("pk_goods.json")
    cfg["documents"][2]["clauses"][0]["variant_id"] = "GD01-V02"  # candidate_variant_unverified
    with pytest.raises(DocumentMakerError) as ei:
        validate_contract_config(cfg, libs)
    assert ei.value.code == "R04_UNVERIFIED_VARIANT"

    cfg2 = _load_cfg("pk_goods.json")
    cfg2["documents"][1]["clauses"][0]["variant_id"] = "GD05-V03"  # deferred
    with pytest.raises(DocumentMakerError) as ei2:
        validate_contract_config(cfg2, libs)
    assert ei2.value.code == "R04_DEFERRED_VARIANT"


def test_rejects_missing_clause_parameter(libs):
    cfg = _load_cfg("pk_goods.json")
    del cfg["documents"][2]["clauses"][0]["parameters"]["price_uom"]
    with pytest.raises(DocumentMakerError) as ei:
        validate_contract_config(cfg, libs)
    assert ei.value.code == "SEL11_MISSING_CLAUSE_PARAM"


def test_rejects_conflicting_overlapping_price_rows(libs):
    cfg = _load_cfg("pk_goods.json")
    cfg["schedules"]["price_rows"].append(
        {
            "price_row_id": "PR-CONFLICT",
            "schedule_id": "PS-BRG",
            "product_id": "BRG-A100",
            "part_revision": "R2",
            "site_id": "PLANT-A",
            "from": "2026-04-01",
            "to_exclusive": "2026-06-01",
            "rate": "2450.00",
            "currency": "INR",
            "uom": "EA",
            "basis": "PO_ISSUE_DATE",
            "document": "G-PRICE",
        }
    )
    with pytest.raises(DocumentMakerError) as ei:
        validate_contract_config(cfg, libs)
    assert ei.value.code == "SEL01_CONFLICTING_PRICE_ROWS"


def test_rejects_unsupported_currency_and_uom(libs):
    cfg = _load_cfg("pk_goods.json")
    cfg["currency"] = "ZZZ"
    with pytest.raises(DocumentMakerError) as ei:
        validate_contract_config(cfg, libs)
    assert ei.value.code == "SEL12_UNSUPPORTED_CURRENCY"

    cfg2 = _load_cfg("pk_goods.json")
    cfg2["schedules"]["price_rows"][0]["uom"] = "BOGUS"
    with pytest.raises(DocumentMakerError) as ei2:
        validate_contract_config(cfg2, libs)
    assert ei2.value.code == "SEL12_UNSUPPORTED_UOM"


def test_rejects_rebate_without_settlement_clause(libs):
    cfg = _load_cfg("pk_goods.json")
    cfg["documents"][4]["clauses"] = [
        c for c in cfg["documents"][4]["clauses"] if c["variant_id"] != "RC02-V01"
    ]
    with pytest.raises(DocumentMakerError) as ei:
        validate_contract_config(cfg, libs)
    assert ei.value.code == "R07_MISSING_SETTLEMENT_CLAUSE"


def test_rejects_forbidden_visible_internal_labels(libs, tmp_path):
    cfg = copy.deepcopy(_load_cfg("pk_goods.json"))
    cfg["supplier"]["legal_name"] = "Mock Supplier Corp"
    with pytest.raises(DocumentMakerError) as ei:
        generate_document("G01", cfg, seed=1, out_dir=tmp_path, convert_pdf=False, libs=libs)
    assert ei.value.code == "HYGIENE_FORBIDDEN_LABEL"


# ---------------------------------------------------------------------------
# 5. Supporting Evidence Fidelity (Observed Values Must Not Be Altered)
# ---------------------------------------------------------------------------
def test_evidence_invoice_preserves_observed_incorrect_rate(libs, tmp_path):
    items = json.loads((CONFIGS_DIR / "evidence_samples.json").read_text(encoding="utf-8"))
    inv_item = next(x for x in items if x["profile_id"] == "E11")
    res = render_evidence(
        document_profile="E11",
        event_record=inv_item["event_record"],
        contract_context=inv_item["contract_context"],
        out_dir=tmp_path,
        template_id=inv_item["template_id"],
        convert_pdf=False,
        libs=libs,
    )
    txt = _docx_full_text(res.docx_path)
    # Must preserve observed billed rate 2500.00 / 2,500,000.00 even though amended contract rate is 2,400.00!
    assert "2500.00" in txt
    assert "2,500,000.00" in txt
    assert "2400.00" not in txt
    assert "{{" not in txt and "}}" not in txt
    assert FORBIDDEN_VISIBLE_TERMS.search(txt) is None
