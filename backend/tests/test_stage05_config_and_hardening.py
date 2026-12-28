"""Stage 05 acceptance tests: config versioning, CUSTOM_GOODS generator, template revisions, incremental cursor hardening."""

from __future__ import annotations

import hashlib
from decimal import Decimal
from urllib.parse import quote

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.settings import Settings

D = Decimal


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _ensure_empty(client: TestClient, adm: dict[str, str]) -> int:
    st = client.get("/api/v1/admin/status", headers=adm).json()
    if st["status"] != "EMPTY":
        r = client.post(
            "/api/v1/admin/reset",
            headers=adm,
            json={"expected_epoch": st["epoch"], "confirmation": "RESET KAW MOCK"},
        )
        assert r.status_code == 200, r.text
        st = client.get("/api/v1/admin/status", headers=adm).json()
    return int(st["epoch"])


def test_stage05_config_versioning_and_custom_goods_run(
    client: TestClient,
    test_settings: Settings,
    migrated_engine: Engine,
) -> None:
    adm = _auth(test_settings.admin_api_key)
    src = _auth(test_settings.source_api_key)

    _ensure_empty(client, adm)
    existing_configs = client.get("/api/v1/admin/configs", headers=adm).json()["configs"]
    latest_rev = max(c["revision"] for c in existing_configs)

    # Invalid draft rejected with zero DB write
    bad_draft = {
        "mode": "CUSTOM_GOODS",
        "plant_id": "PL-01",
        "supplier_id": "SUP-001",
        "quantity": 100,
        "accepted_quantity": 120,
        "contract_price": "2200.00",
        "po_price": "2300.00",
        "invoice_price": "2300.00",
        "replacement_days": 10,
        "business_start": "2026-12-20T09:00:00Z",
        "seed": 42,
        "email_enabled": True,
        "email_delay_minutes": 15,
    }
    bad_res = client.post(
        "/api/v1/admin/configs",
        headers=adm,
        json={"body": bad_draft, "expected_revision": latest_rev},
    )
    assert bad_res.status_code == 422

    # Stale revision rejected with 409
    good_custom = dict(bad_draft, accepted_quantity=80)
    stale_res = client.post(
        "/api/v1/admin/configs",
        headers=adm,
        json={"body": good_custom, "expected_revision": latest_rev + 99},
    )
    assert stale_res.status_code == 409

    # Valid CUSTOM_GOODS save succeeds
    saved = client.post(
        "/api/v1/admin/configs",
        headers=adm,
        json={"body": good_custom, "expected_revision": latest_rev},
    )
    assert saved.status_code == 200, saved.text
    cfg_id = saved.json()["id"]
    assert saved.json()["mode"] == "CUSTOM_GOODS"
    assert saved.json()["derived"]["rejected_quantity"] == 20
    assert saved.json()["derived"]["invoice_total"] == "230000.00"

    # Initialize using saved CUSTOM_GOODS config revision
    epoch = _ensure_empty(client, adm)
    init = client.post(
        "/api/v1/admin/initialize",
        headers=adm,
        json={"expected_epoch": epoch, "config_id": cfg_id, "through_stage": 5, "confirm_reset": False},
    )
    assert init.status_code == 200, init.text
    new_epoch = init.json()["epoch"]
    tag = f"CUS-E{new_epoch}"

    # Verify independent custom source IDs and math (no canonical IDs mixed in)
    inv = client.get(f"/api/v1/erp/invoices/{tag}-INV-001", headers=src).json()["data"]
    assert D(inv["total"]) == D("230000.00")
    qi = client.get(f"/api/v1/qms/inspections/QI-{tag}-GR-001", headers=src).json()["data"]
    assert D(qi["accepted_quantity"]) == D("80")
    assert D(qi["rejected_quantity"]) == D("20")
    assert client.get(f"/api/v1/qms/replacement-requests/{tag}-RR-001", headers=src).status_code == 200
    assert client.get("/api/v1/erp/invoices/INV-1001", headers=src).status_code == 404

    # Advance clock +15m -> generates custom invoice email attachment
    adv = client.post(
        "/api/v1/admin/clock/advance",
        headers=adm,
        json={"expected_epoch": new_epoch, "to": "2026-12-20T09:15:00Z"},
    )
    assert adv.status_code == 200, adv.text
    assert client.get("/api/v1/dms/emails", headers=src).json()["pagination"]["total"] == 1

    # All integrity checks pass on custom run
    val = client.get("/api/v1/admin/validation", headers=adm).json()
    assert val["overall_status"] == "PASS"
    assert val["checks_failed"] == 0

    # Incremental changes cursor pagination & invalid cursor
    assert client.get("/api/v1/changes?cursor=badformat", headers=src).status_code == 422
    p1 = client.get("/api/v1/changes?limit=5", headers=src).json()
    assert p1["epoch"] == new_epoch and p1["has_more"] is True
    p2 = client.get(f"/api/v1/changes?cursor={quote(p1['next_cursor'], safe='')}&limit=100", headers=src).json()
    seqs = [c["sequence"] for c in p1["changes"]] + [c["sequence"] for c in p2["changes"]]
    assert seqs == sorted(set(seqs))


def test_stage05_template_revision_protects_placeholders_and_preserves_history(
    client: TestClient,
    test_settings: Settings,
) -> None:
    adm = _auth(test_settings.admin_api_key)
    src = _auth(test_settings.source_api_key)

    epoch = _ensure_empty(client, adm)
    init = client.post(
        "/api/v1/admin/initialize",
        headers=adm,
        json={"expected_epoch": epoch, "config_id": None, "through_stage": 5, "confirm_reset": False},
    )
    assert init.status_code == 200

    # Capture historical DOC-INV-1001 SHA-256 before editing template
    hist_meta_before = client.get("/api/v1/dms/documents/DOC-INV-1001", headers=src).json()["data"]
    hist_pdf_before = client.get("/api/v1/dms/documents/DOC-INV-1001/download", headers=src).content
    hist_sha_before = hashlib.sha256(hist_pdf_before).hexdigest()
    assert hist_sha_before == hist_meta_before["sha256"]

    tpls = client.get("/api/v1/admin/templates", headers=adm).json()["templates"]
    inv_tpl = next(t for t in tpls if t["template_key"] == "invoice")

    # Removing a protected placeholder must fail 422
    bad_missing = client.post(
        "/api/v1/admin/templates",
        headers=adm,
        json={
            "key": "invoice",
            "base_version": inv_tpl["version"],
            "content": "# INVOICE\nRemoved all placeholders\n",
            "expected_revision": inv_tpl["version"],
        },
    )
    assert bad_missing.status_code == 422
    assert bad_missing.json()["error"]["code"] == "MISSING_REQUIRED_PLACEHOLDERS"

    # Adding an unknown placeholder must fail 422
    bad_unknown = client.post(
        "/api/v1/admin/templates",
        headers=adm,
        json={
            "key": "invoice",
            "base_version": inv_tpl["version"],
            "content": inv_tpl["content"] + "\nExtra: $hacked_var\n",
            "expected_revision": inv_tpl["version"],
        },
    )
    assert bad_unknown.status_code == 422
    assert bad_unknown.json()["error"]["code"] == "UNKNOWN_PLACEHOLDERS"

    # Valid edit saves new immutable version
    new_content = inv_tpl["content"] + "\nUpdated note for future documents.\n"
    saved = client.post(
        "/api/v1/admin/templates",
        headers=adm,
        json={
            "key": "invoice",
            "base_version": inv_tpl["version"],
            "content": new_content,
            "expected_revision": inv_tpl["version"],
        },
    )
    assert saved.status_code == 200, saved.text
    new_ver = saved.json()["version"]
    assert new_ver == inv_tpl["version"] + 1

    # Previewing new version renders real PDF
    prev = client.post(
        "/api/v1/admin/templates/preview",
        headers=adm,
        json={"template_key": "invoice", "version": new_ver, "params": inv_tpl["sample_params"]},
    )
    assert prev.status_code == 200 and prev.content.startswith(b"%PDF")

    # Historical DOC-INV-1001 bytes are completely unchanged
    hist_pdf_after = client.get("/api/v1/dms/documents/DOC-INV-1001/download", headers=src).content
    assert hashlib.sha256(hist_pdf_after).hexdigest() == hist_sha_before
