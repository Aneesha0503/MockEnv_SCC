"""Baseline 003_services: EAM assets/work orders/completions, WFM resources/time, ERP service entries.

Wraps scc-handoff/schema/003_services.sql statement-by-statement and adds named FK indexes.
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from migrations.sql_loader import resolve_schema_file, split_sql_statements

revision = "003_services"
down_revision = "002_goods"
branch_labels = None
depends_on = None

EXTRA_INDEXES = (
    "CREATE INDEX ix_eam_assets_plant_id ON eam.assets(plant_id)",
    "CREATE INDEX ix_eam_work_orders_asset_id ON eam.work_orders(asset_id)",
    "CREATE INDEX ix_eam_work_orders_po_line_id ON eam.work_orders(po_line_id)",
    "CREATE INDEX ix_eam_completions_work_order_id ON eam.completions(work_order_id)",
    "CREATE INDEX ix_wfm_resources_supplier_id ON wfm.resources(supplier_id)",
    "CREATE INDEX ix_wfm_assignments_resource_id ON wfm.assignments(resource_id)",
    "CREATE INDEX ix_wfm_assignments_work_order_id ON wfm.assignments(work_order_id)",
    "CREATE INDEX ix_erp_service_entries_completion_id ON erp.service_entries(completion_id)",
    "CREATE INDEX ix_erp_invoice_lines_service_entry_id ON erp.invoice_lines(service_entry_id)",
    "CREATE INDEX ix_wfm_time_entries_work_on ON wfm.time_entries(work_on)",
)


def upgrade() -> None:
    sql_text = resolve_schema_file("003_services.sql").read_text(encoding="utf-8")
    for statement in split_sql_statements(sql_text):
        op.execute(sa.text(statement))
    for statement in EXTRA_INDEXES:
        op.execute(sa.text(statement))


def downgrade() -> None:
    for statement in (
        "DROP INDEX IF EXISTS erp.ix_erp_invoice_lines_service_entry_id",
        "ALTER TABLE erp.invoice_lines DROP COLUMN IF EXISTS service_entry_id",
        "DROP TABLE IF EXISTS erp.service_entries",
        "DROP TABLE IF EXISTS wfm.time_approvals",
        "DROP TABLE IF EXISTS wfm.time_entries",
        "DROP TABLE IF EXISTS wfm.assignments",
        "DROP TABLE IF EXISTS wfm.resources",
        "DROP TABLE IF EXISTS eam.completions",
        "DROP TABLE IF EXISTS eam.work_orders",
        "DROP TABLE IF EXISTS eam.assets",
    ):
        op.execute(sa.text(statement))
