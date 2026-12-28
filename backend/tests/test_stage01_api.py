"""Stage 01 live API, auth separation, idempotent reset/reinit, PDF integrity, and G01 oracle tests."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote

from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.models import ContractFact
from app.settings import Settings
from migrations.sql_loader import split_sql_statements

HANDOFF_DIR = Path(__file__).resolve().parents[2] / "scc-handoff"
D = Decimal


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _ensure_empty(client: TestClient, admin_headers: dict[str, str]) -> int:
    st = client.get("/api/v1/admin/status", headers=admin_headers).json()
    if st["status"] != "EMPTY":
        r = client.post(
            "/api/v1/admin/reset",
            headers=admin_headers,
            json={"expected_epoch": st["epoch"], "confirmation": "RESET KAW MOCK"},
        )
        assert r.status_code == 200, r.text
        st = client.get("/api/v1/admin/status", headers=admin_headers).json()
    return int(st["epoch"])


def test_health_and_auth_separation(client: TestClient, test_settings: Settings) -> None:
    src = _auth(test_settings.source_api_key)
    adm = _auth(test_settings.admin_api_key)

    h = client.get("/healthz")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"
    assert "secret" not in h.text.lower()

    # Missing/invalid auth -> 401
    assert client.get("/api/v1/erp/invoices").status_code == 401
    assert client.get("/api/v1/erp/invoices", headers=_auth("wrong")).status_code == 401
    assert client.get("/api/v1/admin/status").status_code == 401

    # Source token cannot access admin endpoints -> 403
    assert client.get("/api/v1/admin/status", headers=src).status_code == 403
    assert client.post("/api/v1/admin/initialize", headers=src, json={"expected_epoch": 0, "through_stage": 1}).status_code == 403

    # Private control tables and unimplemented Stage 06 routes -> 404
    assert client.get("/api/v1/control/contract-facts", headers=src).status_code == 404
    assert client.get("/api/v1/control/contract-facts", headers=adm).status_code == 404
    assert client.get("/api/v1/eam/operating-windows", headers=src).status_code == 404

    # Error envelope format
    err = client.get("/api/v1/erp/invoices").json()
    assert "error" in err and {"code", "message", "details"} <= set(err["error"].keys())


def test_template_preview_no_persistence_and_validation(client: TestClient, test_settings: Settings) -> None:
    adm = _auth(test_settings.admin_api_key)
    src = _auth(test_settings.source_api_key)

    _ensure_empty(client, adm)
    before_docs = client.get("/api/v1/dms/documents", headers=src).json()["pagination"]["total"]

    tpl_list = client.get("/api/v1/admin/templates", headers=adm)
    assert tpl_list.status_code == 200
    templates = tpl_list.json()["templates"]
    assert {
        "supply",
        "amendment",
        "purchase_order",
        "inspection",
        "invoice",
    } <= {t["template_key"] for t in templates}

    amendment = next(t for t in templates if t["template_key"] == "amendment")
    preview = client.post(
        "/api/v1/admin/templates/preview",
        headers=adm,
        json={
            "template_key": "amendment",
            "version": 1,
            "params": amendment["sample_params"],
        },
    )
    assert preview.status_code == 200
    assert preview.headers["content-type"].startswith("application/pdf")
    assert preview.content.startswith(b"%PDF")

    after_docs = client.get("/api/v1/dms/documents", headers=src).json()["pagination"]["total"]
    assert after_docs == before_docs
    assert not list(test_settings.storage_root.rglob("*.pdf"))

    # Missing param -> 422
    bad_missing = client.post(
        "/api/v1/admin/templates/preview",
        headers=adm,
        json={"template_key": "amendment", "version": 1, "params": {"title": "Only one"}},
    )
    assert bad_missing.status_code == 422

    # Verify /admin/config and /admin/config/validate accept JSON body cleanly
    cfg_res = client.get("/api/v1/admin/config", headers=adm)
    assert cfg_res.status_code == 200
    val_ok = client.post("/api/v1/admin/config/validate", headers=adm, json=cfg_res.json()["body"])
    assert val_ok.status_code == 200, val_ok.text
    assert val_ok.json()["valid"] is True
    assert val_ok.json()["derived"]["stale_invoice_total_g01"] == "2500000.00"
    val_bad = client.post("/api/v1/admin/config/validate", headers=adm, json={"currency": "USD"})
    assert val_bad.status_code == 200
    assert val_bad.json()["valid"] is False

    # Unknown param -> 422
    bad_unknown = dict(amendment["sample_params"])
    bad_unknown["injected_field"] = "nope"
    res_unknown = client.post(
        "/api/v1/admin/templates/preview",
        headers=adm,
        json={"template_key": "amendment", "version": 1, "params": bad_unknown},
    )
    assert res_unknown.status_code == 422


def test_initialize_g01_oracle_invariants_and_reinitialize(
    client: TestClient,
    test_settings: Settings,
    migrated_engine: Engine,
) -> None:
    adm = _auth(test_settings.admin_api_key)
    src = _auth(test_settings.source_api_key)

    start_epoch = _ensure_empty(client, adm)

    # First initialization
    init1 = client.post(
        "/api/v1/admin/initialize",
        headers=adm,
        json={"expected_epoch": start_epoch, "config_id": None, "through_stage": 1, "confirm_reset": False},
    )
    assert init1.status_code == 200, init1.text
    e1 = init1.json()["epoch"]
    assert e1 == start_epoch + 1
    assert init1.json()["status"] == "READY"

    # Re-initialize while active -> 409
    dup = client.post(
        "/api/v1/admin/initialize",
        headers=adm,
        json={"expected_epoch": e1, "config_id": None, "through_stage": 1, "confirm_reset": False},
    )
    assert dup.status_code == 409

    # Guarded reset rejections leave DB untouched
    assert (
        client.post(
            "/api/v1/admin/reset",
            headers=adm,
            json={"expected_epoch": e1, "confirmation": "WRONG"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/admin/reset",
            headers=adm,
            json={"expected_epoch": e1 + 99, "confirmation": "RESET KAW MOCK"},
        ).status_code
        == 409
    )
    assert client.get("/api/v1/admin/status", headers=adm).json()["status"] == "READY"

    # Run SQL invariants file directly against real PostgreSQL
    invariants_sql = (HANDOFF_DIR / "verification" / "invariants.sql").read_text(encoding="utf-8")
    with migrated_engine.connect() as conn:
        for stmt in split_sql_statements(invariants_sql):
            violations = conn.execute(text(stmt)).all()
            assert violations == [], f"Invariant violated: {stmt} -> {violations}"

    # Admin validation endpoint passes all checks
    val = client.get("/api/v1/admin/validation", headers=adm)
    assert val.status_code == 200
    assert val.json()["overall_status"] == "PASS"
    assert val.json()["checks_failed"] == 0

    # Filtering & composite link ID check
    inv_list = client.get("/api/v1/erp/invoices?supplier_id=SUP-001", headers=src)
    assert inv_list.status_code == 200
    assert inv_list.json()["pagination"]["total"] == 1
    assert client.get("/api/v1/reference/items?supplier_id=SUP-001", headers=src).status_code == 422
    assert client.get("/api/v1/erp/invoices?unknown_filter=1", headers=src).status_code == 422

    link_id = quote("DOC-CV-002:CONTRACT_VERSION:CV-002", safe="")
    link_res = client.get(f"/api/v1/dms/document-links/{link_id}", headers=src)
    assert link_res.status_code == 200
    assert link_res.json()["data"]["target_id"] == "CV-002"

    # Capture epoch 1 documents + business snapshot
    cv1 = client.get("/api/v1/clm/contract-versions/CV-001", headers=src).json()["data"]
    cv2 = client.get("/api/v1/clm/contract-versions/CV-002", headers=src).json()["data"]
    po1 = client.get("/api/v1/erp/purchase-orders/PO-1001", headers=src).json()["data"]
    qi1 = client.get("/api/v1/qms/inspections/QI-GR-1001", headers=src).json()["data"]
    inv1 = client.get("/api/v1/erp/invoices/INV-1001", headers=src).json()["data"]
    inv_lines = client.get("/api/v1/erp/invoice-lines", headers=src).json()["data"]

    assert cv1["status"] == "SUPERSEDED"
    assert cv2["effective_from"] == "2026-12-01"
    assert cv2["executed_on"] == "2026-11-25"
    assert po1["cited_version_id"] == "CV-001"
    assert D(qi1["accepted_quantity"]) == D("1000")
    assert D(inv1["total"]) == D("2500000.00")
    assert sum(D(l["line_total"]) for l in inv_lines) == D(inv1["total"])

    # Ensure NO private/oracle/scenario metadata leaks via source API
    for payload in (cv1, cv2, po1, qi1, inv1):
        for forbidden in ("facts", "facts_sha256", "oracle", "expected_potential", "scenario_id"):
            assert forbidden not in payload

    # Test-side ONLY G01 oracle verification against persisted contract_facts
    oracle = json.loads((HANDOFF_DIR / "fixtures" / "oracle.json").read_text(encoding="utf-8"))["G01"]
    with Session(migrated_engine) as session:
        cv2_facts = session.get(ContractFact, oracle["applicable_version"])
        assert cv2_facts is not None
        applicable_price = D(cv2_facts.facts["unit_price"])
    assert po1["cited_version_id"] == oracle["cited_version"]
    assert cv2["executed_on"] <= po1["ordered_on"]
    assert cv2["effective_from"] <= po1["ordered_on"] < cv2["effective_to"]
    computed_diff = D(inv1["total"]) - applicable_price * D(qi1["accepted_quantity"])
    assert computed_diff == D(oracle["expected_potential"]) == D("100000.00")

    # Download & SHA-256 verify all 5 Stage 01 PDFs
    docs_e1 = client.get("/api/v1/dms/documents", headers=src).json()["data"]
    assert len(docs_e1) == 5
    hashes_e1: dict[str, str] = {}
    for doc in docs_e1:
        dl = client.get(f"/api/v1/dms/documents/{doc['id']}/download", headers=src)
        assert dl.status_code == 200
        assert dl.content.startswith(b"%PDF")
        actual_sha = hashlib.sha256(dl.content).hexdigest()
        assert actual_sha == doc["sha256"]
        hashes_e1[doc["id"]] = actual_sha

    # Check source changes ledger and cursor
    ch1 = client.get("/api/v1/changes?limit=100", headers=src)
    assert ch1.status_code == 200
    assert ch1.json()["epoch"] == e1
    assert len(ch1.json()["changes"]) > 0
    old_cursor = ch1.json()["next_cursor"]

    # Reset and re-initialize -> epoch increments, identical business records and PDF bytes
    rst = client.post(
        "/api/v1/admin/reset",
        headers=adm,
        json={"expected_epoch": e1, "confirmation": "RESET KAW MOCK"},
    )
    assert rst.status_code == 200
    assert rst.json()["status"] == "EMPTY"

    init2 = client.post(
        "/api/v1/admin/initialize",
        headers=adm,
        json={"expected_epoch": e1, "config_id": None, "through_stage": 1, "confirm_reset": False},
    )
    assert init2.status_code == 200
    e2 = init2.json()["epoch"]
    assert e2 == e1 + 1

    # Old epoch cursor returns 409 RESET_REQUIRED
    stale_cur = client.get(f"/api/v1/changes?cursor={quote(old_cursor, safe='')}", headers=src)
    assert stale_cur.status_code == 409

    # PDF hashes match byte-for-byte across reset/reinit!
    docs_e2 = client.get("/api/v1/dms/documents", headers=src).json()["data"]
    assert len(docs_e2) == 5
    hashes_e2 = {d["id"]: d["sha256"] for d in docs_e2}
    assert hashes_e2 == hashes_e1

    # Corrupt file detection test
    target_doc = docs_e2[0]
    disk_file = test_settings.storage_root / target_doc["relative_path"]
    original_bytes = disk_file.read_bytes()
    try:
        disk_file.write_bytes(b"corrupted-bytes")
        corrupt_dl = client.get(f"/api/v1/dms/documents/{target_doc['id']}/download", headers=src)
        assert corrupt_dl.status_code == 500
        assert corrupt_dl.json()["error"]["code"] == "DOCUMENT_CHECKSUM_MISMATCH"
    finally:
        disk_file.write_bytes(original_bytes)

    # Restore clean download after test
    clean_dl = client.get(f"/api/v1/dms/documents/{target_doc['id']}/download", headers=src)
    assert clean_dl.status_code == 200
    assert hashlib.sha256(clean_dl.content).hexdigest() == target_doc["sha256"]
