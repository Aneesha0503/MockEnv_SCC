"""Stage 01 database schema, FK, SQL invariant, settings, and domain validation tests."""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.documents import render_pdf, resolve_safe_storage_path, substitute_template
from app.errors import ApiError
from app.settings import Settings, SettingsError
from app.validation import quantize_money, validate_config_body
from migrations.sql_loader import split_sql_statements

HANDOFF_DIR = Path(__file__).resolve().parents[2] / "scc-handoff"


def test_settings_rejects_identical_tokens_and_prod_db(tmp_path: Path) -> None:
    with pytest.raises(SettingsError):
        Settings(
            mock_db_url="postgresql+psycopg://u:p@127.0.0.1:5432/scc_mock",
            mock_db_name="scc_mock",
            source_api_key="same-token",
            admin_api_key="same-token",
            storage_root=tmp_path / "storage",
            handoff_dir=HANDOFF_DIR,
            frontend_origins=("http://127.0.0.1:5173",),
            implemented_stage=1,
            app_version="0.1.0",
            allow_reset=True,
        ).validate()

    with pytest.raises(SettingsError):
        Settings(
            mock_db_url="postgresql+psycopg://u:p@127.0.0.1:5432/production",
            mock_db_name="production",
            source_api_key="src-tok",
            admin_api_key="adm-tok",
            storage_root=tmp_path / "storage",
            handoff_dir=HANDOFF_DIR,
            frontend_origins=("http://127.0.0.1:5173",),
            implemented_stage=1,
            app_version="0.1.0",
            allow_reset=True,
        ).validate()


def test_migrations_create_only_mock_schemas_and_stage01_tables(migrated_engine: Engine) -> None:
    expected_schemas = {"reference", "erp", "clm", "qms", "eam", "wfm", "dms", "control"}
    with migrated_engine.connect() as conn:
        schemas = {
            r[0]
            for r in conn.execute(
                text(
                    """
                    SELECT schema_name FROM information_schema.schemata
                    WHERE schema_name NOT LIKE 'pg_%'
                      AND schema_name NOT IN ('information_schema', 'public')
                    """
                )
            ).all()
        }
        assert schemas == expected_schemas

        tables = {
            f"{r[0]}.{r[1]}"
            for r in conn.execute(
                text(
                    """
                    SELECT table_schema, table_name FROM information_schema.tables
                    WHERE table_schema = ANY(:schemas) AND table_type = 'BASE TABLE'
                    """
                ),
                {"schemas": list(expected_schemas)},
            ).all()
        }
        # 27 (001+002) + 8 (003_services) + 4 (004_recovery) = 39 tables
        assert len(tables) == 39, f"Expected 39 tables, got {len(tables)}: {sorted(tables)}"
        # Stage 03 and 04 tables exist; Stage 06 optional tables do NOT exist yet
        assert "eam.work_orders" in tables
        assert "wfm.time_entries" in tables
        assert "erp.service_entries" in tables
        assert "erp.claims" in tables
        assert "eam.operating_windows" not in tables

        # Verify all foreign keys reference valid existing tables/columns
        fk_count = conn.execute(
            text(
                """
                SELECT COUNT(*) FROM information_schema.table_constraints
                WHERE constraint_type = 'FOREIGN KEY' AND table_schema = ANY(:schemas)
                """
            ),
            {"schemas": list(expected_schemas)},
        ).scalar_one()
        assert fk_count >= 40

        # Verify Alembic revision is exactly 004_recovery
        rev = conn.execute(text("SELECT version_num FROM public.alembic_version")).scalar_one()
        assert rev == "004_recovery"


def test_db_constraints_reject_invalid_fk_currency_qty_and_math(migrated_engine: Engine) -> None:
    with Session(migrated_engine) as session:
        # Missing supplier FK on contract
        with pytest.raises(IntegrityError):
            session.execute(
                text(
                    """
                    INSERT INTO clm.contracts (id, supplier_id, plant_id, title, kind, starts_on, ends_on)
                    VALUES ('BAD-C1', 'NO-SUCH-SUP', 'NO-SUCH-PL', 'Bad', 'SUPPLY', '2026-01-01', '2027-01-01')
                    """
                )
            )
            session.flush()
        session.rollback()

        # Invalid item kind/UOM pairing
        with pytest.raises(IntegrityError):
            session.execute(
                text(
                    """
                    INSERT INTO reference.items (id, name, kind, uom)
                    VALUES ('BAD-I1', 'Bad', 'GOODS', 'HOUR')
                    """
                )
            )
            session.flush()
        session.rollback()

        # Setup minimal valid parents in a rolled-back transaction to test PO/invoice checks
        session.execute(
            text("INSERT INTO reference.plants (id, code, name, city) VALUES ('T-PL', 'T-01', 'Test', 'Test')")
        )
        session.execute(
            text(
                "INSERT INTO erp.suppliers (id, name, category, email) VALUES ('T-SUP', 'Test Sup', 'GOODS', 't@example.com')"
            )
        )
        session.execute(
            text("INSERT INTO reference.items (id, name, kind, uom) VALUES ('T-ITM', 'Part', 'GOODS', 'EA')")
        )
        session.execute(
            text(
                """
                INSERT INTO clm.contracts (id, supplier_id, plant_id, title, kind, starts_on, ends_on)
                VALUES ('T-CON', 'T-SUP', 'T-PL', 'Test', 'SUPPLY', '2026-01-01', '2027-01-01')
                """
            )
        )
        session.execute(
            text(
                """
                INSERT INTO clm.contract_versions (id, contract_id, version_no, executed_on, effective_from, effective_to, status)
                VALUES ('T-CV', 'T-CON', 1, '2025-12-20', '2026-01-01', '2027-01-01', 'EXECUTED')
                """
            )
        )
        # Non-INR currency must be rejected
        with pytest.raises(IntegrityError):
            session.execute(
                text(
                    """
                    INSERT INTO erp.purchase_orders (id, supplier_id, plant_id, cited_version_id, ordered_on, currency, status)
                    VALUES ('T-PO-BAD', 'T-SUP', 'T-PL', 'T-CV', '2026-12-01', 'USD', 'APPROVED')
                    """
                )
            )
            session.flush()
        session.rollback()

    with Session(migrated_engine) as session:
        session.execute(
            text("INSERT INTO reference.plants (id, code, name, city) VALUES ('T-PL', 'T-01', 'Test', 'Test')")
        )
        session.execute(
            text(
                "INSERT INTO erp.suppliers (id, name, category, email) VALUES ('T-SUP', 'Test Sup', 'GOODS', 't@example.com')"
            )
        )
        session.execute(
            text("INSERT INTO reference.items (id, name, kind, uom) VALUES ('T-ITM', 'Part', 'GOODS', 'EA')")
        )
        session.execute(
            text(
                """
                INSERT INTO clm.contracts (id, supplier_id, plant_id, title, kind, starts_on, ends_on)
                VALUES ('T-CON', 'T-SUP', 'T-PL', 'Test', 'SUPPLY', '2026-01-01', '2027-01-01')
                """
            )
        )
        session.execute(
            text(
                """
                INSERT INTO clm.contract_versions (id, contract_id, version_no, executed_on, effective_from, effective_to, status)
                VALUES ('T-CV', 'T-CON', 1, '2025-12-20', '2026-01-01', '2027-01-01', 'EXECUTED')
                """
            )
        )
        session.execute(
            text(
                """
                INSERT INTO erp.purchase_orders (id, supplier_id, plant_id, cited_version_id, ordered_on, currency, status)
                VALUES ('T-PO', 'T-SUP', 'T-PL', 'T-CV', '2026-12-01', 'INR', 'APPROVED')
                """
            )
        )
        session.execute(
            text(
                """
                INSERT INTO erp.po_lines (id, po_id, line_no, item_id, quantity, uom, unit_price, due_on)
                VALUES ('T-POL', 'T-PO', 1, 'T-ITM', 10, 'EA', 100.00, '2026-12-10')
                """
            )
        )
        session.execute(
            text(
                """
                INSERT INTO erp.invoices (id, po_id, invoice_no, invoice_on, received_on, currency, status, total, submission_channel)
                VALUES ('T-INV', 'T-PO', 'T-INV', '2026-12-11', '2026-12-11', 'INR', 'APPROVED', 1000.00, 'PORTAL')
                """
            )
        )
        # Impossible invoice line sum (10 * 100 != 999.99) must be rejected by CHECK constraint
        with pytest.raises(IntegrityError):
            session.execute(
                text(
                    """
                    INSERT INTO erp.invoice_lines (id, invoice_id, line_no, po_line_id, quantity, unit_price, line_total)
                    VALUES ('T-IL-BAD', 'T-INV', 1, 'T-POL', 10, 100.00, 999.99)
                    """
                )
            )
            session.flush()
        session.rollback()


def test_decimal_rounding_and_path_traversal_guards(tmp_path: Path) -> None:
    assert quantize_money(Decimal("10.005")) == Decimal("10.01")
    assert quantize_money(Decimal("2500.00") * Decimal("1000")) == Decimal("2500000.00")

    root = tmp_path / "storage"
    root.mkdir()
    with pytest.raises(ApiError) as exc1:
        resolve_safe_storage_path(root, "../escape.pdf")
    assert exc1.value.status_code in (400, 403)

    with pytest.raises(ApiError) as exc2:
        resolve_safe_storage_path(root, "/etc/passwd")
    assert exc2.value.status_code in (400, 403)


def test_template_deterministic_pdf_bytes() -> None:
    tpl = "# $title\n\n## Details\nPrice: $price\n"
    rendered = substitute_template(tpl, {"title": "Test", "price": "2400.00"})
    b1 = render_pdf(rendered, title="Test")
    b2 = render_pdf(rendered, title="Test")
    assert b1.startswith(b"%PDF")
    assert b1 == b2


def test_config_validator_accepts_canonical_and_rejects_bad_custom() -> None:
    import json

    canonical = json.loads((HANDOFF_DIR / "fixtures" / "config.json").read_text(encoding="utf-8"))
    ok = validate_config_body(canonical, HANDOFF_DIR)
    assert ok["valid"] is True
    assert ok["derived"]["stale_invoice_total_g01"] == "2500000.00"

    bad_custom = {
        "mode": "CUSTOM_GOODS",
        "business_start": "2026-12-20T09:00:00Z",
        "supplier_id": "SUP-001",
        "plant_id": "PL-01",
        "quantity": 100,
        "accepted_quantity": 150,
        "contract_price": "2400.00",
        "po_price": "2500.00",
        "invoice_price": "2500.00",
        "replacement_days": 10,
        "seed": 42,
        "email_delay_minutes": 10,
        "email_enabled": True,
    }
    bad = validate_config_body(bad_custom, HANDOFF_DIR)
    assert bad["valid"] is False
    assert any(e["path"] == "accepted_quantity" for e in bad["errors"])


def test_invariants_sql_zero_violations_helper() -> None:
    # Ensure invariants.sql itself is cleanly splittable into 7 SELECT statements
    sql_text = (HANDOFF_DIR / "verification" / "invariants.sql").read_text(encoding="utf-8")
    stmts = split_sql_statements(sql_text)
    assert len(stmts) == 7
