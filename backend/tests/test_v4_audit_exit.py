"""Phase D: Automated Round 2 Manager Audit Exit Checklist verification suite."""

from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from app.main import create_app
from app.settings import Settings
from app.v4.config import load_preset
from app.v4.db_setup import apply_v4_schema, create_v4_readonly_engine
from app.v4.events import advance_v4_clock, execute_v4_event, list_v4_events
from app.v4.generator import generate_v4_dataset

REPO_ROOT = Path(__file__).resolve().parents[2]


def _owner_url() -> str:
    url = os.environ.get("TEST_V4_DB_URL", "").strip()
    if not url:
        pytest.skip("TEST_V4_DB_URL not set")
    return url


def test_manager_round2_exit_checklist(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    owner_url = _owner_url()
    app_pw = os.environ.get("V4_APP_DB_PASSWORD", "scc_app_local_readonly")
    monkeypatch.setenv("V4_APP_DB_PASSWORD", app_pw)
    monkeypatch.setenv("V4_DB_URL", owner_url)

    engine = create_engine(owner_url, pool_pre_ping=True)
    applied = apply_v4_schema(engine)
    assert "007_runtime_role_and_sim_state.sql" in applied

    cfg = load_preset("dev_balanced")
    res = generate_v4_dataset(engine, cfg, tmp_path)
    tenant_id = res["tenant_id"]

    # 1. All documents on disk match DB sha256 (multi-format: PDF, DOCX, JSON, plus EML messages)
    with engine.begin() as conn:
        conn.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": tenant_id})
        docs = conn.execute(
            text("SELECT id, title, storage_ref, sha256, media_type FROM document.document_assets")
        ).mappings().all()
        assert len(docs) >= 100
        media_types = {d["media_type"] for d in docs}
        assert "application/pdf" in media_types
        assert "application/vnd.openxmlformats-officedocument.wordprocessingml.document" in media_types
        assert "application/json" in media_types
        for d in docs:
            fp = tmp_path / d["storage_ref"]
            assert fp.is_file(), f"Missing file on disk: {fp}"
            actual = hashlib.sha256(fp.read_bytes()).hexdigest()
            assert actual == d["sha256"], f"SHA mismatch for {d['title']}"

        # All email messages have real .eml files at body_ref
        msgs = conn.execute(text("SELECT message_key, body_ref FROM communication.communication_messages")).mappings().all()
        assert len(msgs) >= 90
        for m in msgs:
            assert m["body_ref"], f"Blank body_ref on {m['message_key']}"
            assert (tmp_path / m["body_ref"]).is_file(), f"Missing .eml file: {m['body_ref']}"

        # 2. Zero leaked scenario IDs in live enterprise business keys
        leaked_checks = [
            ("maintenance.work_orders", "work_order_no"),
            ("quality.warranty_claims", "claim_no"),
            ("quality.replacement_requests", "request_no"),
            ("quality.quality_certificates", "certificate_no"),
            ("finance.credit_entitlements", "entitlement_no"),
            ("finance.credit_debit_notes", "note_no"),
            ("finance.credit_recovery_events", "source_ref"),
            ("procurement.service_entries", "entry_no"),
        ]
        bad_tokens = ["S07", "G02", "A01", "C01", "S03", "Q02", "E03", "X15", "R02", "E01"]
        for tbl, col in leaked_checks:
            for tok in bad_tokens:
                hits = conn.execute(
                    text(f"SELECT count(*)::int FROM {tbl} WHERE COALESCE({col}, '') LIKE :pat"),
                    {"pat": f"%{tok}%"},
                ).scalar()
                assert hits == 0, f"Leaked scenario token '{tok}' in {tbl}.{col} ({hits} hits)"

        # 3. Zero non-goods contracts routed through goods_receipts
        bad_grns = conn.execute(
            text(
                """
                SELECT count(*)::int
                FROM procurement.goods_receipts gr
                JOIN procurement.purchase_orders po ON po.id = gr.purchase_order_id
                JOIN contract.contracts c ON c.id = po.contract_id
                WHERE c.contract_family IN ('maintenance', 'logistics', 'it_saas', 'msa_sow', 'construction_capex')
                """
            )
        ).scalar()
        assert bad_grns == 0, f"Found {bad_grns} service/non-goods contracts on goods_receipts!"

        # 4. Zero blank source_record_key across core transactional tables
        for tbl in (
            "contract.contracts",
            "procurement.purchase_orders",
            "procurement.goods_receipts",
            "procurement.service_entries",
            "finance.invoices",
            "maintenance.work_orders",
        ):
            blanks = conn.execute(
                text(f"SELECT count(*)::int FROM {tbl} WHERE source_record_key IS NULL OR trim(source_record_key) = ''")
            ).scalar()
            assert blanks == 0, f"Found {blanks} blank source_record_key rows in {tbl}"

        # 5. Operational volumes (no 1-row shells!)
        assert conn.execute(text("SELECT count(*)::int FROM procurement.purchase_orders")).scalar() >= 150
        assert conn.execute(text("SELECT count(*)::int FROM procurement.goods_receipts")).scalar() >= 50
        assert conn.execute(text("SELECT count(*)::int FROM procurement.service_entries")).scalar() >= 40
        assert conn.execute(text("SELECT count(*)::int FROM maintenance.assets")).scalar() >= 25
        assert conn.execute(text("SELECT count(*)::int FROM maintenance.work_orders")).scalar() >= 80
        assert conn.execute(text("SELECT count(*)::int FROM quality.inspections")).scalar() >= 60
        assert conn.execute(text("SELECT count(*)::int FROM quality.nonconformance_reports")).scalar() >= 8
        assert conn.execute(text("SELECT count(*)::int FROM quality.warranty_claims")).scalar() >= 10
        assert conn.execute(text("SELECT count(*)::int FROM finance.credit_entitlements")).scalar() >= 15
        assert conn.execute(text("SELECT count(*)::int FROM trade.tariff_measures")).scalar() >= 24
        assert conn.execute(text("SELECT count(*)::int FROM risk.beneficial_ownership_links")).scalar() >= 12
        assert conn.execute(text("SELECT count(*)::int FROM supplier.supplier_certifications WHERE status = 'revoked'")).scalar() >= 1
        assert conn.execute(text("SELECT count(*)::int FROM supplier.suppliers WHERE parent_supplier_id IS NOT NULL")).scalar() >= 8
        assert conn.execute(text("SELECT count(*)::int FROM supplier.suppliers WHERE lifecycle_status = 'suspended'")).scalar() >= 2
        assert conn.execute(text("SELECT count(*)::int FROM platform.service_accounts")).scalar() >= 8
        assert conn.execute(text("SELECT count(*)::int FROM platform.retention_policies")).scalar() >= 4
        assert conn.execute(text("SELECT count(*)::int FROM document.document_extraction_runs")).scalar() >= 50
        assert conn.execute(text("SELECT count(*)::int FROM document.extracted_facts")).scalar() >= 50

        # 6. Site calendars populated with real country holidays
        empty_hols = conn.execute(
            text("SELECT count(*)::int FROM organisation.site_calendars WHERE jsonb_array_length(holidays) = 0")
        ).scalar()
        assert empty_hols == 0

        # 7. Distinct FX providers & AVG_MONTHLY across 2 years
        fx_cnt = conn.execute(text("SELECT count(*)::int FROM finance.fx_rate_sets")).scalar()
        assert fx_cnt >= 300
        avg_cnt = conn.execute(text("SELECT count(*)::int FROM finance.fx_rate_sets WHERE rate_type = 'AVG_MONTHLY'")).scalar()
        assert avg_cnt >= 100
        same_rates = conn.execute(
            text(
                """
                SELECT count(*)::int
                FROM finance.fx_rate_sets a
                JOIN finance.fx_rate_sets b
                  ON a.fixing_date = b.fixing_date AND a.quote_currency = b.quote_currency AND a.rate_type = b.rate_type
                WHERE a.provider = 'ECB_REF' AND b.provider = 'FED_H10' AND a.rate = b.rate
                """
            )
        ).scalar()
        assert same_rates == 0, "ECB_REF and FED_H10 must publish distinct rates!"

        # 8. FX-scaled rebates & credits (no $83 JPY toys!)
        min_jpy_rebate = conn.execute(
            text("SELECT MIN(threshold_amount) FROM commercial.rebate_programs WHERE currency = 'JPY'")
        ).scalar()
        if min_jpy_rebate is not None:
            assert Decimal(str(min_jpy_rebate)) >= Decimal("10000000.00")

        # 9. US direct production goods tax exemption
        us_goods_tax = conn.execute(
            text(
                """
                SELECT count(*)::int
                FROM finance.invoice_tax_lines itl
                JOIN finance.invoice_lines il ON il.id = itl.invoice_line_id
                WHERE itl.jurisdiction = 'US' AND il.line_type = 'goods' AND itl.rate > 0
                """
            )
        ).scalar()
        assert us_goods_tax == 0, "US direct production goods must be tax-exempt!"

        # 10. Active cert IDs for repeatable trigger test
        certs = [str(r[0]) for r in conn.execute(text("SELECT id FROM supplier.supplier_certifications WHERE status = 'active' LIMIT 2")).all()]
        assert len(certs) == 2

    # 11. Real RLS enforcement under non-superuser NOBYPASSRLS scc_app role!
    ro_engine = create_v4_readonly_engine(owner_url, app_password=app_pw)
    monkeypatch.setenv("V4_APP_DB_URL", ro_engine.url.render_as_string(hide_password=False))
    with ro_engine.begin() as conn:
        role_info = conn.execute(
            text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
        ).first()
        assert role_info == (False, False), f"scc_app must be NOSUPERUSER NOBYPASSRLS, got {role_info}"
        conn.execute(text("SELECT set_config('app.current_tenant_id', '00000000-0000-4000-8000-999999999999', true)"))
        fake_rows = conn.execute(text("SELECT count(*)::int FROM supplier.suppliers")).scalar()
        assert fake_rows == 0, f"RLS leak! Fake tenant saw {fake_rows} rows"
        with pytest.raises(DBAPIError):
            conn.execute(text("DELETE FROM supplier.suppliers"))
    with ro_engine.begin() as conn:
        conn.execute(text("SELECT set_config('app.current_tenant_id', :tid, true)"), {"tid": tenant_id})
        real_rows = conn.execute(text("SELECT count(*)::int FROM supplier.suppliers")).scalar()
        assert real_rows == 50

    # 12. Repeatable events, synthetic business_time stamping, and NEW-BYTE DMS replacement
    r_c1 = execute_v4_event(engine, "EXPIRE_SUPPLIER_CERT", target_id=certs[0], storage_root=tmp_path)
    r_c1_retry = execute_v4_event(engine, "EXPIRE_SUPPLIER_CERT", target_id=certs[0], storage_root=tmp_path)
    r_c2 = execute_v4_event(engine, "EXPIRE_SUPPLIER_CERT", target_id=certs[1], storage_root=tmp_path)
    assert r_c1["outcome"] == "executed"
    assert r_c1_retry["outcome"] == "skipped_idempotent"
    assert r_c2["outcome"] == "executed"
    assert r_c1["business_time"] == "2026-06-30T23:59:59Z"

    dms_r = execute_v4_event(engine, "REPLACE_DMS_DOCUMENT", idempotency_key="dms-test-1", storage_root=tmp_path)
    assert dms_r["details"]["new_sha256"] != dms_r["details"]["previous_sha256"]

    # Clock advance + automatic tick
    adv = advance_v4_clock(engine, "2027-01-15T12:00:00Z")
    assert adv["business_time"] == "2027-01-15T12:00:00Z"
    assert list_v4_events(engine)["business_time"] == "2027-01-15T12:00:00Z"

    # 13. API Auth (401 unauth, 403 source->admin, 200 valid) & typed read-only source APIs
    settings = Settings(
        mock_db_url=owner_url,
        mock_db_name=os.environ.get("TEST_V4_DB_NAME", "scc_v4_test"),
        source_api_key="test-source-token-xyz",
        admin_api_key="test-admin-token-xyz",
        auth_enabled=True,
        storage_root=tmp_path.resolve(),
        handoff_dir=(REPO_ROOT / "scc-handoff").resolve(),
        frontend_origins=("http://127.0.0.1:5173",),
        implemented_stage=5,
        app_version="0.5.0",
        allow_reset=True,
    )
    app = create_app(settings)
    with TestClient(app) as tc:
        assert tc.get("/api/v1/v4/events").status_code == 401
        assert tc.get("/api/v1/admin/status").status_code == 401
        assert tc.get("/api/v1/v4/source/suppliers").status_code == 401
        # SOURCE_API_KEY cannot hit admin endpoints!
        assert tc.get("/api/v1/v4/events", headers={"Authorization": "Bearer test-source-token-xyz"}).status_code == 403
        # SOURCE_API_KEY CAN read typed v4 source APIs & download doc matching SHA-256!
        s_hdr = {"Authorization": "Bearer test-source-token-xyz"}
        sup_resp = tc.get("/api/v1/v4/source/suppliers?limit=10", headers=s_hdr)
        assert sup_resp.status_code == 200
        assert sup_resp.json()["pagination"]["total"] == 50
        assert tc.get("/api/v1/v4/source/service-entries?limit=5", headers=s_hdr).status_code == 200
        assert tc.get("/api/v1/v4/source/changes?limit=5", headers=s_hdr).status_code == 200
        doc_resp = tc.get("/api/v1/v4/source/documents?limit=5", headers=s_hdr)
        assert doc_resp.status_code == 200
        first_doc = doc_resp.json()["data"][0]
        dl = tc.get(f"/api/v1/v4/source/documents/{first_doc['id']}/download", headers=s_hdr)
        assert dl.status_code == 200
        assert hashlib.sha256(dl.content).hexdigest() == first_doc["sha256"]
        # ADMIN_API_KEY works on events
        assert tc.get("/api/v1/v4/events", headers={"Authorization": "Bearer test-admin-token-xyz"}).status_code == 200
