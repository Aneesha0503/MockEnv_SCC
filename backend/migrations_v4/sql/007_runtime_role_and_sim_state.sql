-- SCC v4 Remediation Migration (Wave 7):
-- 1. Dedicated RLS-protected synthetic clock table (kept in public so the 13 source-side
--    schemas remain exactly the 149 canonical v4 tables).
-- 2. procurement.service_entries.source_record_key for 100% source traceability parity.
-- 3. Non-superuser, NOBYPASSRLS, read-only runtime DB role `scc_app` for source APIs.

-- 1. Single authoritative synthetic clock
CREATE TABLE IF NOT EXISTS public.v4_simulation_state (
    tenant_id UUID PRIMARY KEY REFERENCES platform.tenants(id) ON DELETE CASCADE,
    current_business_time TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CALL public.app_apply_tenant_rls('public', 'v4_simulation_state');

-- 2. Ensure service_entries carries source_record_key like POs, GRNs, invoices, work orders
ALTER TABLE procurement.service_entries
    ADD COLUMN IF NOT EXISTS source_record_key TEXT NULL;

-- 3. Idempotently create non-superuser, NOBYPASSRLS read-only role `scc_app`
--    (password is assigned at runtime via V4_APP_DB_PASSWORD env var in db_setup.py).
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'scc_app') THEN
        CREATE ROLE scc_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
    ELSE
        ALTER ROLE scc_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA
    platform, organisation, commercial, supplier, document, contract,
    procurement, quality, maintenance, finance, trade, risk, communication, public
TO scc_app;

GRANT SELECT ON ALL TABLES IN SCHEMA
    platform, organisation, commercial, supplier, document, contract,
    procurement, quality, maintenance, finance, trade, risk, communication
TO scc_app;

GRANT SELECT ON public.v4_simulation_state TO scc_app;
GRANT EXECUTE ON FUNCTION public.app_current_tenant_id() TO scc_app;

ALTER DEFAULT PRIVILEGES IN SCHEMA
    platform, organisation, commercial, supplier, document, contract,
    procurement, quality, maintenance, finance, trade, risk, communication
GRANT SELECT ON TABLES TO scc_app;

-- Optional index for fast cursor/date queries on change feed & source APIs
CREATE INDEX IF NOT EXISTS idx_audit_events_occurred_at
    ON platform.audit_events (tenant_id, occurred_at, id);
CREATE INDEX IF NOT EXISTS idx_po_source_record_key
    ON procurement.purchase_orders (tenant_id, source_system_key, source_record_key);
CREATE INDEX IF NOT EXISTS idx_se_source_record_key
    ON procurement.service_entries (tenant_id, source_system_key, source_record_key);
CREATE INDEX IF NOT EXISTS idx_inv_source_record_key
    ON finance.invoices (tenant_id, source_system_key, source_record_key);
CREATE INDEX IF NOT EXISTS idx_wo_source_record_key
    ON maintenance.work_orders (tenant_id, source_system_key, source_record_key);
CREATE INDEX IF NOT EXISTS idx_con_source_record_key
    ON contract.contracts (tenant_id, source_system_key, source_record_key);
