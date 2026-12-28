"""Stage 04 acceptance tests: R01/R03 rebate & financial recovery, overapplication & wrong-supplier guards."""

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


def _reset_and_init_stage4(client: TestClient, adm: dict[str, str]) -> int:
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
        json={"expected_epoch": st["epoch"], "config_id": None, "through_stage": 4, "confirm_reset": False},
    )
    assert init.status_code == 200, init.text
    return int(init.json()["epoch"])


def test_stage04_rebate_recovery_lifecycle_and_oracle(
    client: TestClient,
    test_settings: Settings,
    migrated_engine: Engine,
) -> None:
    adm = _auth(test_settings.admin_api_key)
    src = _auth(test_settings.source_api_key)

    epoch = _reset_and_init_stage4(client, adm)
    oracle = json.loads((HANDOFF_DIR / "fixtures" / "oracle.json").read_text(encoding="utf-8"))["R01_R03"]

    # Verify 12 eligible paid steel invoices in 2025 sum to exactly 25,000,000.00
    pay_apps = _many(client, "/api/v1/erp/payment-applications?supplier_id=SUP-003", src)
    assert len(pay_apps) == 12
    eligible_paid = sum(D(a["amount"]) for a in pay_apps if "2025-01-01" <= a["applied_on"] < "2026-01-01")
    assert eligible_paid == D(oracle["eligible_paid_spend"]) == D("25000000.00")

    # Separate open Dec 2026 invoice INV-3013 outside eligible period
    inv_3013 = client.get("/api/v1/erp/invoices/INV-3013", headers=src).json()["data"]
    assert D(inv_3013["total"]) == D("2000000.00")
    assert inv_3013["invoice_on"] >= "2026-01-01"

    # Initial applied credit 300k -> initial outstanding 200k (test-only oracle)
    entitlement = eligible_paid * D(oracle["rate"])
    assert entitlement == D(oracle["entitlement"]) == D("500000.00")
    initial_credits = sum(D(a["amount"]) for a in _many(client, "/api/v1/erp/credit-applications", src))
    assert initial_credits == D(oracle["initial_applied"]) == D("300000.00")
    assert entitlement - initial_credits == D(oracle["initial_outstanding"]) == D("200000.00")

    # Advance to 2026-12-24T09:00:00Z -> claim approve, agree settlement, issue credit, apply credit
    adv = client.post(
        "/api/v1/admin/clock/advance",
        headers=adm,
        json={"expected_epoch": epoch, "to": "2026-12-24T09:00:00Z"},
    )
    assert adv.status_code == 200, adv.text
    exec_keys = [e["event_key"] for e in adv.json()["executions"]]
    assert all(
        k in exec_keys
        for k in ("rebate-claim-approve", "rebate-settlement", "rebate-issue-credit", "rebate-apply-credit")
    )

    clm2 = client.get("/api/v1/erp/claims/CLM-3002", headers=src).json()["data"]
    set2 = client.get("/api/v1/erp/settlement-agreements/SET-3002", headers=src).json()["data"]
    cr2 = client.get("/api/v1/erp/credit-notes/CR-3002", headers=src).json()["data"]
    ca2 = client.get("/api/v1/erp/credit-applications/CA-3002", headers=src).json()["data"]
    assert D(clm2["claimed_amount"]) == D(oracle["new_claim"]) == D("200000.00")
    assert D(clm2["approved_amount"]) == D(oracle["new_approved"]) == D("180000.00")
    assert D(set2["agreed_amount"]) == D(oracle["new_agreed"]) == D("150000.00")
    assert D(cr2["amount"]) == D(oracle["new_issued"]) == D("150000.00")
    assert D(ca2["amount"]) == D(oracle["new_applied"]) == D("120000.00")
    assert D(set2["agreed_amount"]) - D(ca2["amount"]) == D(oracle["new_settlement_remaining"]) == D("30000.00")

    total_credits = sum(D(a["amount"]) for a in _many(client, "/api/v1/erp/credit-applications", src))
    assert total_credits == D("420000.00")
    assert entitlement - total_credits == D(oracle["overall_unrecovered_entitlement"]) == D("80000.00")

    # Verify rebate agreement and credit note PDFs exist and match SHA-256
    for doc_id in ("DOC-CV-005", "DOC-CR-3001", "DOC-CR-3002"):
        meta = client.get(f"/api/v1/dms/documents/{doc_id}", headers=src).json()["data"]
        pdf = client.get(f"/api/v1/dms/documents/{doc_id}/download", headers=src).content
        assert pdf.startswith(b"%PDF")
        assert hashlib.sha256(pdf).hexdigest() == meta["sha256"]

    # Run all SQL invariant files on real PostgreSQL -> 0 violations
    with migrated_engine.connect() as conn:
        for fname in ("invariants.sql", "invariants_stage03.sql", "invariants_stage04.sql"):
            sql_text = (HANDOFF_DIR / "verification" / fname).read_text(encoding="utf-8")
            for stmt in split_sql_statements(sql_text):
                assert conn.execute(text(stmt)).all() == [], f"{fname} violated: {stmt}"

    val = client.get("/api/v1/admin/validation", headers=adm).json()
    assert val["overall_status"] == "PASS"
    assert val["checks_failed"] == 0


def test_stage04_rejects_overapplication_and_wrong_supplier(
    client: TestClient,
    test_settings: Settings,
    migrated_engine: Engine,
) -> None:
    adm = _auth(test_settings.admin_api_key)
    epoch = _reset_and_init_stage4(client, adm)
    client.post(
        "/api/v1/admin/clock/advance",
        headers=adm,
        json={"expected_epoch": epoch, "to": "2026-12-24T09:00:00Z"},
    )
    st = client.get("/api/v1/admin/status", headers=adm).json()
    run_id = st["run_id"]
    cfg_id = st["active_config_id"]

    with migrated_engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO control.events (id, run_id, event_key, event_type, due_at, config_id, payload, status, attempts)
                VALUES (:id1, :run_id, 'bad-overapply', 'APPLY_CREDIT', '2026-12-24T09:00:00Z', :cfg_id,
                        '{"id":"CA-BAD-1","credit_id":"CR-3002","invoice_id":"INV-3013","amount":"50000.00"}'::jsonb, 'PENDING', 0),
                       (:id2, :run_id, 'bad-wrong-sup', 'APPLY_CREDIT', '2026-12-24T09:00:00Z', :cfg_id,
                        '{"id":"CA-BAD-2","credit_id":"CR-3002","invoice_id":"INV-1001","amount":"1000.00"}'::jsonb, 'PENDING', 0)
                """
            ),
            {
                "id1": f"EVT-E{epoch}-bad-overapply",
                "id2": f"EVT-E{epoch}-bad-wrong-sup",
                "run_id": run_id,
                "cfg_id": cfg_id,
            },
        )

    r1 = client.post("/api/v1/admin/events/bad-overapply/execute", headers=adm, json={"expected_epoch": epoch})
    assert r1.status_code == 422 and r1.json()["error"]["code"] == "CREDIT_OVERAPPLICATION"

    r2 = client.post("/api/v1/admin/events/bad-wrong-sup/execute", headers=adm, json={"expected_epoch": epoch})
    assert r2.status_code == 422 and r2.json()["error"]["code"] == "SUPPLIER_MISMATCH"

    with migrated_engine.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM erp.credit_applications WHERE id LIKE 'CA-BAD-%'")).scalar_one() == 0
