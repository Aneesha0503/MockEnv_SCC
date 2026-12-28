"""Stage 03 acceptance tests: services vertical (EAM/WFM/SES), S01/S02 oracle, ADD_SERVICE_APPROVALS, invalid WFM."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.settings import Settings
from migrations.sql_loader import split_sql_statements

HANDOFF_DIR = Path(__file__).resolve().parents[2] / "scc-handoff"
D = Decimal


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _many(client: TestClient, path: str, headers: dict[str, str]) -> list[dict]:
    out: list[dict] = []
    offset = 0
    while True:
        sep = "&" if "?" in path else "?"
        page = client.get(f"{path}{sep}limit=100&offset={offset}", headers=headers).json()["data"]
        out.extend(page)
        if len(page) < 100:
            return out
        offset += len(page)


def _reset_and_init_stage3(client: TestClient, adm: dict[str, str]) -> int:
    st = client.get("/api/v1/admin/status", headers=adm).json()
    if st["status"] != "EMPTY":
        r = client.post(
            "/api/v1/admin/reset",
            headers=adm,
            json={"expected_epoch": st["epoch"], "confirmation": "RESET KAW MOCK"},
        )
        assert r.status_code == 200, r.text
        st = client.get("/api/v1/admin/status", headers=adm).json()
    init = client.post(
        "/api/v1/admin/initialize",
        headers=adm,
        json={"expected_epoch": st["epoch"], "config_id": None, "through_stage": 3, "confirm_reset": False},
    )
    assert init.status_code == 200, init.text
    return int(init.json()["epoch"])


def test_stage03_services_lifecycle_and_oracle(
    client: TestClient,
    test_settings: Settings,
    migrated_engine: Engine,
) -> None:
    adm = _auth(test_settings.admin_api_key)
    src = _auth(test_settings.source_api_key)

    epoch = _reset_and_init_stage3(client, adm)
    oracle = json.loads((HANDOFF_DIR / "fixtures" / "oracle.json").read_text(encoding="utf-8"))["S01_S02"]

    # Verify EAM/WFM/SES initial source records
    assert client.get("/api/v1/eam/assets/AS-001", headers=src).status_code == 200
    assert client.get("/api/v1/eam/work-orders/WO-001", headers=src).status_code == 200
    assert client.get("/api/v1/eam/completions/COMP-001", headers=src).status_code == 200
    assert client.get("/api/v1/wfm/resources?supplier_id=SUP-002", headers=src).json()["pagination"]["total"] == 6
    assert client.get("/api/v1/wfm/assignments?supplier_id=SUP-002", headers=src).json()["pagination"]["total"] == 6

    entries = _many(client, "/api/v1/wfm/time-entries", src)
    approvals = _many(client, "/api/v1/wfm/time-approvals", src)
    assert len(entries) == 106
    assert len(approvals) == 106
    initial_hours = sum(D(a["approved_hours"]) for a in approvals)
    assert initial_hours == D(oracle["initial_approved"]) == D("848.00")

    ses = client.get("/api/v1/erp/service-entries/SES-001", headers=src).json()["data"]
    assert D(ses["accepted_hours"]) == D(oracle["billed_hours"]) == D("880.00")
    inv = client.get("/api/v1/erp/invoices/INV-2001", headers=src).json()["data"]
    assert D(inv["total"]) == D("440000.00")
    inv_line = client.get("/api/v1/erp/invoice-lines/INV-2001-1", headers=src).json()["data"]
    assert inv_line["service_entry_id"] == "SES-001"

    # Initial test-only oracle diff: (880 - 848) * 500 = 16000.00
    assert (D(ses["accepted_hours"]) - initial_hours) * D("500.00") == D(oracle["initial"]) == D("16000.00")

    # Verify Stage 03 documents exist & pass SHA-256 download check
    for doc_id in ("DOC-CV-004", "DOC-PO-2001", "DOC-INV-2001", "DOC-COMP-001", "DOC-TIME-001"):
        meta = client.get(f"/api/v1/dms/documents/{doc_id}", headers=src).json()["data"]
        pdf = client.get(f"/api/v1/dms/documents/{doc_id}/download", headers=src).content
        assert pdf.startswith(b"%PDF")
        assert hashlib.sha256(pdf).hexdigest() == meta["sha256"]

    # Advance to 2026-12-20T13:00:00Z -> executes prior Stage 02 events + ADD_SERVICE_APPROVALS
    adv = client.post(
        "/api/v1/admin/clock/advance",
        headers=adm,
        json={"expected_epoch": epoch, "to": "2026-12-20T13:00:00Z"},
    )
    assert adv.status_code == 200, adv.text
    executed_keys = [e["event_key"] for e in adv.json()["executions"]]
    assert "add-service-evidence" in executed_keys

    # Verify 3 new entries appended (original 106 intact) -> 872 approved hours -> 4000.00 potential
    approvals_after = _many(client, "/api/v1/wfm/time-approvals", src)
    assert len(approvals_after) == 109
    after_hours = sum(D(a["approved_hours"]) for a in approvals_after)
    assert after_hours == D(oracle["after_evidence"]) == D("872.00")
    assert (D(ses["accepted_hours"]) - after_hours) * D("500.00") == D(oracle["after"]) == D("4000.00")

    # Verify added substitute & offsite entries have explicit authorized reasons
    te_201 = client.get("/api/v1/wfm/time-entries/TE-0201", headers=src).json()["data"]
    te_203 = client.get("/api/v1/wfm/time-entries/TE-0203", headers=src).json()["data"]
    assert te_201["work_kind"] == "SUBSTITUTE"
    assert te_203["work_kind"] == "OFFSITE"
    apr_201 = client.get("/api/v1/wfm/time-approvals/APR-TE-0201", headers=src).json()["data"]
    apr_203 = client.get("/api/v1/wfm/time-approvals/APR-TE-0203", headers=src).json()["data"]
    assert "substitute" in apr_201["reason"].lower()
    assert "offsite" in apr_203["reason"].lower()

    # Verify rendered service approval PDF
    sappr_meta = client.get("/api/v1/dms/documents/DOC-SAPPR-WO-001", headers=src).json()["data"]
    sappr_pdf = client.get("/api/v1/dms/documents/DOC-SAPPR-WO-001/download", headers=src).content
    assert sappr_pdf.startswith(b"%PDF")
    assert hashlib.sha256(sappr_pdf).hexdigest() == sappr_meta["sha256"]

    # Run invariants.sql + invariants_stage03.sql directly on PostgreSQL -> 0 violations
    with migrated_engine.connect() as conn:
        for fname in ("invariants.sql", "invariants_stage03.sql"):
            sql_text = (HANDOFF_DIR / "verification" / fname).read_text(encoding="utf-8")
            for stmt in split_sql_statements(sql_text):
                assert conn.execute(text(stmt)).all() == [], f"{fname} violated: {stmt}"

    val = client.get("/api/v1/admin/validation", headers=adm).json()
    assert val["overall_status"] == "PASS"
    assert val["checks_failed"] == 0


def test_stage03_invalid_wfm_event_rejected_and_rolled_back(
    client: TestClient,
    test_settings: Settings,
    migrated_engine: Engine,
) -> None:
    adm = _auth(test_settings.admin_api_key)
    epoch = _reset_and_init_stage3(client, adm)
    status = client.get("/api/v1/admin/status", headers=adm).json()
    run_id = status["run_id"]
    cfg_id = status["active_config_id"]

    # Inject an invalid service approval event with work_on outside assignment window
    with migrated_engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO control.events (id, run_id, event_key, event_type, due_at, config_id, payload, status, attempts)
                VALUES (:id, :run_id, 'bad-wfm-date', 'ADD_SERVICE_APPROVALS', '2026-12-20T09:00:00Z', :cfg_id,
                        '{"work_order_id":"WO-001","approvals":[{"id":"TE-BAD-1","assignment_id":"ASS-001","work_on":"2026-12-15","hours":"8.00","kind":"OFFSITE"}]}'::jsonb,
                        'PENDING', 0)
                """
            ),
            {"id": f"EVT-E{epoch}-bad-wfm-date", "run_id": run_id, "cfg_id": cfg_id},
        )

    res = client.post(
        "/api/v1/admin/events/bad-wfm-date/execute",
        headers=adm,
        json={"expected_epoch": epoch},
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "INVALID_DATE"

    with migrated_engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM wfm.time_entries WHERE id = 'TE-BAD-1'")).scalar_one() == 0
        row = conn.execute(
            text("SELECT status, attempts FROM control.events WHERE id = :id"),
            {"id": f"EVT-E{epoch}-bad-wfm-date"},
        ).one()
        assert row[0] == "FAILED" and row[1] == 1
