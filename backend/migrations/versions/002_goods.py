"""Baseline 002_goods: ERP goods procurement, QMS inspections/replacements, DMS emails, and FK indexes.

Wraps scc-handoff/schema/002_goods.sql statement-by-statement and adds named FK/filter indexes
per scc-handoff/schema/README.md.
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from migrations.sql_loader import resolve_schema_file, split_sql_statements

revision = "002_goods"
down_revision = "001_core"
branch_labels = None
depends_on = None

EXTRA_INDEXES = (
    # Remaining foreign-key indexes from 001_core
    "CREATE INDEX ix_clm_contracts_plant_id ON clm.contracts(plant_id)",
    "CREATE INDEX ix_clm_contract_versions_predecessor_id ON clm.contract_versions(predecessor_id)",
    "CREATE INDEX ix_control_contract_facts_template_version_id ON control.contract_facts(template_version_id)",
    "CREATE INDEX ix_control_runs_config_id ON control.runs(config_id)",
    "CREATE INDEX ix_control_events_config_id ON control.events(config_id)",
    "CREATE INDEX ix_control_event_actions_event_id ON control.event_actions(event_id)",
    "CREATE INDEX ix_control_event_actions_config_id ON control.event_actions(config_id)",
    # Remaining foreign-key indexes from 002_goods
    "CREATE INDEX ix_erp_purchase_orders_plant_id ON erp.purchase_orders(plant_id)",
    "CREATE INDEX ix_erp_purchase_orders_cited_version_id ON erp.purchase_orders(cited_version_id)",
    "CREATE INDEX ix_erp_po_lines_item_id ON erp.po_lines(item_id)",
    "CREATE INDEX ix_qms_replacement_receipts_request_id ON qms.replacement_receipts(request_id)",
    "CREATE INDEX ix_erp_invoice_holds_invoice_id ON erp.invoice_holds(invoice_id)",
    "CREATE INDEX ix_erp_payments_supplier_id ON erp.payments(supplier_id)",
    "CREATE INDEX ix_erp_payment_applications_payment_id ON erp.payment_applications(payment_id)",
    "CREATE INDEX ix_dms_emails_source_event_id ON dms.emails(source_event_id)",
    "CREATE INDEX ix_dms_email_attachments_document_id ON dms.email_attachments(document_id)",
    # Updated-at / business-date list filter indexes
    "CREATE INDEX ix_erp_purchase_orders_ordered_on ON erp.purchase_orders(ordered_on)",
    "CREATE INDEX ix_erp_invoices_invoice_on ON erp.invoices(invoice_on)",
    "CREATE INDEX ix_dms_documents_issued_on ON dms.documents(issued_on)",
)


def upgrade() -> None:
    sql_text = resolve_schema_file("002_goods.sql").read_text(encoding="utf-8")
    for statement in split_sql_statements(sql_text):
        op.execute(sa.text(statement))
    for statement in EXTRA_INDEXES:
        op.execute(sa.text(statement))


def downgrade() -> None:
    for statement in (
        "DROP TABLE IF EXISTS dms.email_attachments",
        "DROP TABLE IF EXISTS dms.emails",
        "DROP TABLE IF EXISTS erp.payment_applications",
        "DROP TABLE IF EXISTS erp.payments",
        "DROP TABLE IF EXISTS erp.invoice_holds",
        "DROP TABLE IF EXISTS erp.invoice_lines",
        "DROP TABLE IF EXISTS erp.invoices",
        "DROP TABLE IF EXISTS qms.replacement_receipts",
        "DROP TABLE IF EXISTS qms.replacement_requests",
        "DROP TABLE IF EXISTS qms.inspections",
        "DROP TABLE IF EXISTS erp.receipts",
        "DROP TABLE IF EXISTS erp.po_lines",
        "DROP TABLE IF EXISTS erp.purchase_orders",
        "DROP INDEX IF EXISTS control.ix_control_event_actions_config_id",
        "DROP INDEX IF EXISTS control.ix_control_event_actions_event_id",
        "DROP INDEX IF EXISTS control.ix_control_events_config_id",
        "DROP INDEX IF EXISTS control.ix_control_runs_config_id",
        "DROP INDEX IF EXISTS control.ix_control_contract_facts_template_version_id",
        "DROP INDEX IF EXISTS clm.ix_clm_contract_versions_predecessor_id",
        "DROP INDEX IF EXISTS clm.ix_clm_contracts_plant_id",
    ):
        op.execute(sa.text(statement))
