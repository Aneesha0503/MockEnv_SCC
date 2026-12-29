"""Automated verification tests for SCC v4 config catalog, source-side schema, and generator."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from app.v4.config import V4ConfigError, config_hash, list_presets, load_preset, validate_v4_config
from app.v4.db_setup import EXPECTED_TABLE_COUNT, count_v4_tables
from app.v4.generator import generate_v4_dataset


def test_all_v4_presets_validate() -> None:
    presets = list_presets()
    assert {"smoke_mini", "dev_balanced", "v4_full_scale"} <= set(presets)
    for name in presets:
        cfg = load_preset(name)
        assert cfg["meta"]["reporting_currency"] == "USD"
        assert cfg["contracts_and_amendments"]["min_contracts_per_supplier"] >= 3
        assert cfg["meta"]["replace_previous_run"] is True


def test_v4_config_rejects_bad_ratios_and_dates() -> None:
    cfg = load_preset("smoke_mini")
    cfg["enterprise_scale"]["site_type_mix"]["plant"] = 0.99
    with pytest.raises(V4ConfigError, match="ratios must sum to 1.0"):
        validate_v4_config(cfg)

    cfg2 = load_preset("smoke_mini")
    cfg2["clock_and_horizon"]["history_start"] = "2027-01-01"
    with pytest.raises(V4ConfigError, match="history_start must be before history_end"):
        validate_v4_config(cfg2)


def _v4_engine():
    db_url = os.environ.get("TEST_V4_DB_URL")
    if not db_url:
        pytest.skip("TEST_V4_DB_URL not set")
    return create_engine(db_url)


def test_v4_schema_counts_and_append_only_triggers() -> None:
    engine = _v4_engine()
    counts = count_v4_tables(engine)
    assert len(counts) == 13
    assert sum(counts.values()) == EXPECTED_TABLE_COUNT

    # Append-only trigger blocks UPDATE/DELETE on an actual row in audit_events
    with engine.connect() as conn:
        tx = conn.begin()
        try:
            conn.execute(
                text(
                    """
                    INSERT INTO platform.tenants (id, tenant_key, name)
                    VALUES ('00000000-0000-4000-8000-000000000001', 'rls-test-tenant', 'RLS Test')
                    ON CONFLICT (tenant_key) DO NOTHING
                    """
                )
            )
            tid = conn.execute(
                text("SELECT id FROM platform.tenants WHERE tenant_key = 'rls-test-tenant'")
            ).scalar_one()
            conn.execute(
                text("SELECT set_config('app.current_tenant_id', :tid, true)"),
                {"tid": str(tid)},
            )
            conn.execute(
                text(
                    """
                    INSERT INTO platform.audit_events (tenant_id, actor, action, resource_type)
                    VALUES (:tid, 'tester', 'ORIGINAL', 'test')
                    """
                ),
                {"tid": tid},
            )
            with pytest.raises(DBAPIError, match="append-only"):
                conn.execute(text("UPDATE platform.audit_events SET action = 'TAMPERED'"))
        finally:
            tx.rollback()


def test_v4_generator_determinism_replace_and_size(tmp_path: Path) -> None:
    engine = _v4_engine()
    cfg = load_preset("dev_balanced")
    r1 = generate_v4_dataset(engine, cfg, tmp_path)
    r2 = generate_v4_dataset(engine, cfg, tmp_path)

    # Identical deterministic output & no row accumulation across runs
    assert r1["tenant_id"] == r2["tenant_id"]
    assert r1["config_hash"] == r2["config_hash"] == config_hash(cfg)
    assert r1["counts"] == r2["counts"]
    assert r2["counts"]["supplier.suppliers"] == 50
    assert r2["counts"]["contract.contracts"] >= 150
    assert r2["counts"]["finance.fx_rate_sets"] >= 4
    assert r2["counts"]["trade.tariff_measures"] >= 1
    assert r2["counts"]["risk.screening_matches"] >= 1
    assert r2["counts"]["maintenance.work_orders"] >= 1

    # Verify all 7 cross-wave FKs added in 006_fks_and_indexes.sql exist
    expected_fks = {
        "fk_psq_supplier_site",
        "fk_comm_sched_contract_line",
        "fk_index_rule_pricing_term",
        "fk_rebate_program_contract",
        "fk_sup_cap_evidence_doc",
        "fk_rep_comm_invoice_line",
        "fk_rep_comm_credit_line",
    }
    with engine.connect() as conn:
        found_fks = {
            r[0]
            for r in conn.execute(
                text("SELECT conname FROM pg_constraint WHERE conname = ANY(:names)"),
                {"names": list(expected_fks)},
            ).all()
        }
    assert expected_fks <= found_fks, f"Missing FKs: {expected_fks - found_fks}"

    # Verify all 23 contract.* tables are populated!
    contract_tables_populated = [k for k in r2["counts"] if k.startswith("contract.") and r2["counts"][k] > 0]
    assert len(contract_tables_populated) == 23, f"Only {len(contract_tables_populated)}/23 contract tables populated: {sorted(contract_tables_populated)}"
    assert r2["counts"]["commercial.commercial_schedules"] > 0
    assert r2["counts"]["commercial.rebate_programs"] > 0
    assert r2["counts"]["document.extracted_clauses"] > 0
    assert r2["counts"]["document.document_classifications"] > 0

    # Verify real DOCX contract files exist on disk
    docx_files = list((tmp_path / "v4" / "current_run" / "documents").glob("*.docx"))
    assert len(docx_files) > 0
    assert docx_files[0].stat().st_size > 5000

    # Verify all 14 core v4 scenarios exist in isolated fixtures
    import json as _json
    exp_path = tmp_path / "v4" / "isolated_fixtures" / "expected_outcomes.json"
    assert exp_path.is_file()
    exp_data = _json.loads(exp_path.read_text(encoding="utf-8"))
    expected_core = {"C01", "G02", "S07", "A01", "E03", "E04", "E01", "G03", "S03", "Q02", "L02", "M01", "A03", "R02"}
    assert expected_core <= set(exp_data["scenarios"].keys()), f"Missing scenarios: {expected_core - set(exp_data['scenarios'].keys())}"

    # Verify deep Phase 2 operational tables are populated
    for tbl in (
        "procurement.service_entries",
        "procurement.delivery_events",
        "quality.warranty_claims",
        "quality.replacement_commercial_links",
        "quality.quality_certificates",
        "maintenance.maintenance_acceptances",
        "finance.credit_note_applications",
        "trade.origin_determinations",
        "risk.beneficial_ownership_links",
        "risk.risk_exposures",
        "communication.message_attachments",
    ):
        assert r2["counts"].get(tbl, 0) > 0, f"Expected rows in {tbl}"

    # Total footprint strictly under 200 MB budget
    with engine.connect() as conn:
        db_mb = float(conn.execute(text("SELECT pg_database_size(current_database()) / (1024.0 * 1024.0)")).scalar())
    assert db_mb + r2["storage_mb"] < 200.0
