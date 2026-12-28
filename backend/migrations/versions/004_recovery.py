"""Baseline 004_recovery: ERP claims, settlement agreements, credit notes, and credit applications.

Wraps scc-handoff/schema/004_recovery.sql statement-by-statement and adds named FK indexes.
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from migrations.sql_loader import resolve_schema_file, split_sql_statements

revision = "004_recovery"
down_revision = "003_services"
branch_labels = None
depends_on = None

EXTRA_INDEXES = (
    "CREATE INDEX ix_erp_claims_contract_version_id ON erp.claims(contract_version_id)",
    "CREATE INDEX ix_erp_claims_supplier_id ON erp.claims(supplier_id)",
    "CREATE INDEX ix_erp_settlement_agreements_claim_id ON erp.settlement_agreements(claim_id)",
    "CREATE INDEX ix_erp_credit_notes_supplier_id ON erp.credit_notes(supplier_id)",
    "CREATE INDEX ix_erp_credit_applications_credit_id ON erp.credit_applications(credit_id)",
)


def upgrade() -> None:
    sql_text = resolve_schema_file("004_recovery.sql").read_text(encoding="utf-8")
    for statement in split_sql_statements(sql_text):
        op.execute(sa.text(statement))
    for statement in EXTRA_INDEXES:
        op.execute(sa.text(statement))


def downgrade() -> None:
    for statement in (
        "DROP TABLE IF EXISTS erp.credit_applications",
        "DROP TABLE IF EXISTS erp.credit_notes",
        "DROP TABLE IF EXISTS erp.settlement_agreements",
        "DROP TABLE IF EXISTS erp.claims",
    ):
        op.execute(sa.text(statement))
