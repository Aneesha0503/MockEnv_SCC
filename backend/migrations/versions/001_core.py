"""Baseline 001_core: schemas, reference, CLM, DMS, and control tables.

Wraps scc-handoff/schema/001_core.sql statement-by-statement.
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from migrations.sql_loader import resolve_schema_file, split_sql_statements

revision = "001_core"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    sql_text = resolve_schema_file("001_core.sql").read_text(encoding="utf-8")
    for statement in split_sql_statements(sql_text):
        op.execute(sa.text(statement))


def downgrade() -> None:
    for statement in (
        "DROP TABLE IF EXISTS control.event_actions",
        "DROP TABLE IF EXISTS control.events",
        "DROP TABLE IF EXISTS control.source_changes",
        "DROP TABLE IF EXISTS dms.document_links",
        "DROP TABLE IF EXISTS dms.documents",
        "DROP TABLE IF EXISTS control.contract_facts",
        "DROP TABLE IF EXISTS clm.contract_versions",
        "DROP TABLE IF EXISTS clm.contracts",
        "DROP TABLE IF EXISTS control.runs",
        "DROP TABLE IF EXISTS control.template_versions",
        "DROP TABLE IF EXISTS control.config_versions",
        "DROP TABLE IF EXISTS reference.items",
        "DROP TABLE IF EXISTS erp.suppliers",
        "DROP TABLE IF EXISTS reference.plants",
        "DROP SCHEMA IF EXISTS control",
        "DROP SCHEMA IF EXISTS dms",
        "DROP SCHEMA IF EXISTS wfm",
        "DROP SCHEMA IF EXISTS eam",
        "DROP SCHEMA IF EXISTS qms",
        "DROP SCHEMA IF EXISTS clm",
        "DROP SCHEMA IF EXISTS erp",
        "DROP SCHEMA IF EXISTS reference",
    ):
        op.execute(sa.text(statement))
