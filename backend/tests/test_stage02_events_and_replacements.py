"""Stage 02 acceptance tests: G02/G03 replacements, INV-1002, EML attachment SHA, clock/pause/resume, idempotency, rollback."""

from __future__ import annotations

import hashlib
import json
from decimal import Decimal
from email import policy
from email.parser import BytesParser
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


def _reset_and_init_stage2(client: TestClient, adm: dict[str, str]) -> int:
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
        json={"expected_epoch": st["epoch"], "config_id": None, "through_stage": 2, "confirm_reset": False},
    )
    assert init.status_code == 200, init.text
    return int(init.json()["epoch"])


def test_stage02_full_lifecycle_oracle_and_email_attachment(
    client: TestClient,
    test_settings: Settings,
    migrated_engine: Engine,
) -> None:
    adm = _auth(test_settings.admin_api_key)
    src = _auth(test_settings.source_api_key)

    epoch = _reset_and_init_stage2(client, adm)
    oracle = json.loads((HANDOFF_DIR / "fixtures" / "oracle.json").read_text(encoding="utf-8"))["G02_G03"]

    # Initial scheduled events are all PENDING
    ev_list = client.get("/api/v1/admin/events", headers=adm).json()
    assert [e["event_key"] for e in ev_list["events"]] == [
        "invoice-1002",
        "replacement-20",
        "replacement-30",
    ]
    assert all(e["status"] == "PENDING" for e in ev_list["events"])
    assert client.get("/api/v1/dms/emails", headers=src).json()["pagination"]["total"] == 0

    # Wrong epoch and premature execution must reject
    assert (
        client.post(
            "/api/v1/admin/events/invoice-1002/execute",
            headers=adm,
            json={"expected_epoch": epoch + 10},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/admin/events/replacement-20/execute",
            headers=adm,
            json={"expected_epoch": epoch},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/admin/clock/advance",
            headers=adm,
            json={"expected_epoch": epoch, "to": "2026-12-19T00:00:00Z"},
        ).status_code
        == 409
    )

    # Pause blocks clock advance; resume restores READY
    assert client.post("/api/v1/admin/pause", headers=adm, json={"expected_epoch": epoch}).json()["status"] == "PAUSED"
    assert (
        client.post(
            "/api/v1/admin/clock/advance",
            headers=adm,
            json={"expected_epoch": epoch, "to": "2026-12-20T09:10:00Z"},
        ).status_code
        == 409
    )
    assert client.post("/api/v1/admin/resume", headers=adm, json={"expected_epoch": epoch}).json()["status"] == "READY"

    # Initial G02 state: 950 accepted, 50 rejected -> 125000.00 potential
    qi2 = client.get("/api/v1/qms/inspections/QI-GR-1002", headers=src).json()["data"]
    rr = client.get("/api/v1/qms/replacement-requests/RR-1002", headers=src).json()["data"]
    assert D(qi2["accepted_quantity"]) == D("950")
    assert D(qi2["rejected_quantity"]) == D("50")
    assert rr["due_on"] == oracle["replacement_due_on"] == "2026-12-26"
    assert (D("1000") - D(qi2["accepted_quantity"])) * D("2500.00") == D(oracle["initial"]) == D("125000.00")

    # Execute invoice-1002 at 09:00 -> creates INV-1002 + PDF and enqueues email-inv-1002 at 09:10
    ex_inv = client.post(
        "/api/v1/admin/events/invoice-1002/execute",
        headers=adm,
        json={"expected_epoch": epoch},
    )
    assert ex_inv.status_code == 200, ex_inv.text
    assert ex_inv.json()["execution"]["enqueued"] == ["email-inv-1002"]

    inv2 = client.get("/api/v1/erp/invoices/INV-1002", headers=src).json()["data"]
    assert D(inv2["total"]) == D("2500000.00")
    assert inv2["submission_channel"] == "EMAIL"
    inv_pdf_res = client.get("/api/v1/dms/documents/DOC-INV-1002/download", headers=src)
    assert inv_pdf_res.status_code == 200 and inv_pdf_res.content.startswith(b"%PDF")
    inv_pdf_bytes = inv_pdf_res.content
    inv_pdf_sha = hashlib.sha256(inv_pdf_bytes).hexdigest()

    # Email not yet generated before +10m
    assert client.get("/api/v1/dms/emails", headers=src).json()["pagination"]["total"] == 0

    # Advance +10m to 2026-12-20T09:10:00Z -> generates exactly one EML with identical PDF attachment bytes
    adv10 = client.post(
        "/api/v1/admin/clock/advance",
        headers=adm,
        json={"expected_epoch": epoch, "to": "2026-12-20T09:10:00Z"},
    )
    assert adv10.status_code == 200, adv10.text
    emails = client.get("/api/v1/dms/emails", headers=src).json()["data"]
    assert len(emails) == 1
    eml_doc_id = emails[0]["document_id"]
    eml_raw = client.get(f"/api/v1/dms/documents/{eml_doc_id}/download", headers=src).content
    parsed = BytesParser(policy=policy.default).parsebytes(eml_raw)
    attachments = list(parsed.iter_attachments())
    assert len(attachments) == 1
    att_bytes = attachments[0].get_payload(decode=True)
    assert att_bytes == inv_pdf_bytes
    assert hashlib.sha256(att_bytes).hexdigest() == inv_pdf_sha

    # Duplicate execute is strictly idempotent (still 1 invoice, 1 email)
    replay = client.post(
        "/api/v1/admin/events/invoice-1002/execute",
        headers=adm,
        json={"expected_epoch": epoch},
    )
    assert replay.status_code == 200
    assert replay.json()["execution"]["idempotent_replay"] is True
    assert client.get("/api/v1/dms/emails", headers=src).json()["pagination"]["total"] == 1
    assert client.get("/api/v1/erp/invoices", headers=src).json()["pagination"]["total"] == 2

    # Advance to noon -> GR-1003 accepted 20 -> total 970 -> 75000.00
    adv_noon = client.post(
        "/api/v1/admin/clock/advance",
        headers=adm,
        json={"expected_epoch": epoch, "to": "2026-12-20T12:00:00Z"},
    )
    assert adv_noon.status_code == 200
    qi3 = client.get("/api/v1/qms/inspections/QI-GR-1003", headers=src).json()["data"]
    assert D(qi3["accepted_quantity"]) == D("20")
    total_acc = D(qi2["accepted_quantity"]) + D(qi3["accepted_quantity"])
    assert (D("1000") - total_acc) * D("2500.00") == D(oracle["after_20"]) == D("75000.00")

    # Advance to Dec 27 -> past due date, 30 still outstanding
    adv_27 = client.post(
        "/api/v1/admin/clock/advance",
        headers=adm,
        json={"expected_epoch": epoch, "to": "2026-12-27T09:00:00Z"},
    )
    assert adv_27.status_code == 200
    assert adv_27.json()["executions"] == []
    assert client.get("/api/v1/qms/replacement-requests/RR-1002", headers=src).json()["data"]["due_on"] == "2026-12-26"

    # Advance to Dec 29 -> GR-1004 accepted 30 -> total 1000 -> 0.00, late history preserved
    adv_29 = client.post(
        "/api/v1/admin/clock/advance",
        headers=adm,
        json={"expected_epoch": epoch, "to": "2026-12-29T09:00:00Z"},
    )
    assert adv_29.status_code == 200
    qi4 = client.get("/api/v1/qms/inspections/QI-GR-1004", headers=src).json()["data"]
    gr4 = client.get("/api/v1/erp/receipts/GR-1004", headers=src).json()["data"]
    assert D(qi4["accepted_quantity"]) == D("30")
    assert gr4["received_on"] == oracle["last_replacement_on"] == "2026-12-29"
    assert gr4["received_on"] > rr["due_on"]
    total_acc_final = total_acc + D(qi4["accepted_quantity"])
    assert (D("1000") - total_acc_final) * D("2500.00") == D(oracle["after_30"]) == D("0.00")

    # Still exactly 2 invoices (no extra invoice generated for replacements)
    assert client.get("/api/v1/erp/invoices", headers=src).json()["pagination"]["total"] == 2

    # SQL invariants and admin validation pass completely
    invariants_sql = (HANDOFF_DIR / "verification" / "invariants.sql").read_text(encoding="utf-8")
    with migrated_engine.connect() as conn:
        for stmt in split_sql_statements(invariants_sql):
            assert conn.execute(text(stmt)).all() == [], f"Invariant violated: {stmt}"

    val = client.get("/api/v1/admin/validation", headers=adm).json()
    assert val["overall_status"] == "PASS"
    assert val["checks_failed"] == 0


def test_stage02_failed_event_rolls_back_and_records_error(
    client: TestClient,
    test_settings: Settings,
    migrated_engine: Engine,
) -> None:
    adm = _auth(test_settings.admin_api_key)
    epoch = _reset_and_init_stage2(client, adm)

    # Advance through all canonical replacements first (RR-1002 is now 50/50 fulfilled)
    adv = client.post(
        "/api/v1/admin/clock/advance",
        headers=adm,
        json={"expected_epoch": epoch, "to": "2026-12-29T09:00:00Z"},
    )
    assert adv.status_code == 200

    # Inject a synthetic overfill replacement event directly on the test DB to verify rollback
    run_id = client.get("/api/v1/admin/status", headers=adm).json()["run_id"]
    cfg_id = client.get("/api/v1/admin/status", headers=adm).json()["active_config_id"]
    with migrated_engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO control.events (id, run_id, event_key, event_type, due_at, config_id, payload, status, attempts)
                VALUES (:id, :run_id, 'bad-overfill', 'ACCEPT_REPLACEMENT', '2026-12-29T09:00:00Z', :cfg_id,
                        '{"receipt_id":"GR-BAD-OVER","request_id":"RR-1002","quantity":"5"}'::jsonb, 'PENDING', 0)
                """
            ),
            {"id": f"EVT-E{epoch}-bad-overfill", "run_id": run_id, "cfg_id": cfg_id},
        )

    fail_res = client.post(
        "/api/v1/admin/events/bad-overfill/execute",
        headers=adm,
        json={"expected_epoch": epoch},
    )
    assert fail_res.status_code == 422
    assert fail_res.json()["error"]["code"] == "REPLACEMENT_OVERFILL"

    # Verify rollback left no GR-BAD-OVER receipt or PDF behind, and event recorded FAILED + attempts=1
    with migrated_engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM erp.receipts WHERE id = 'GR-BAD-OVER'")).scalar_one() == 0
        row = conn.execute(
            text("SELECT status, attempts, last_error FROM control.events WHERE id = :id"),
            {"id": f"EVT-E{epoch}-bad-overfill"},
        ).one()
        assert row[0] == "FAILED"
        assert row[1] == 1
        assert "exceeds remaining" in row[2]
    assert not (test_settings.storage_root / f"epoch_{epoch}" / "DOC-QI-GR-BAD-OVER.pdf").exists()
