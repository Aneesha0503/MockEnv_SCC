-- SCC v4 Source-Side Enterprise Schema — Bootstrap (Wave 0)
-- Tenant topology: Single shared multi-tenant PostgreSQL database with
-- composite (tenant_id, id) foreign keys + RLS (ENABLE + FORCE).
-- Effective dating: Half-open [valid_from, valid_to) with CHECK constraints.

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS btree_gist;

-- 13 Source-side / Enterprise schemas (SCC-owned schemas excluded by design)
CREATE SCHEMA IF NOT EXISTS platform;
CREATE SCHEMA IF NOT EXISTS organisation;
CREATE SCHEMA IF NOT EXISTS commercial;
CREATE SCHEMA IF NOT EXISTS supplier;
CREATE SCHEMA IF NOT EXISTS document;
CREATE SCHEMA IF NOT EXISTS contract;
CREATE SCHEMA IF NOT EXISTS procurement;
CREATE SCHEMA IF NOT EXISTS quality;
CREATE SCHEMA IF NOT EXISTS maintenance;
CREATE SCHEMA IF NOT EXISTS finance;
CREATE SCHEMA IF NOT EXISTS trade;
CREATE SCHEMA IF NOT EXISTS risk;
CREATE SCHEMA IF NOT EXISTS communication;

-- Transaction-scoped tenant context helper for RLS
CREATE OR REPLACE FUNCTION public.app_current_tenant_id()
RETURNS UUID
LANGUAGE sql
STABLE
AS $$
    SELECT NULLIF(current_setting('app.current_tenant_id', true), '')::UUID;
$$;

-- Append-only guard trigger function
CREATE OR REPLACE FUNCTION public.app_prevent_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Table %.% is append-only; % is not permitted', TG_TABLE_SCHEMA, TG_TABLE_NAME, TG_OP;
END;
$$;

-- Helper to enable + force RLS with standard tenant isolation policy
CREATE OR REPLACE PROCEDURE public.app_apply_tenant_rls(p_schema TEXT, p_table TEXT)
LANGUAGE plpgsql
AS $$
DECLARE
    v_full TEXT := format('%I.%I', p_schema, p_table);
BEGIN
    EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY', v_full);
    EXECUTE format('ALTER TABLE %s FORCE ROW LEVEL SECURITY', v_full);
    EXECUTE format('DROP POLICY IF EXISTS tenant_isolation ON %s', v_full);
    EXECUTE format(
        'CREATE POLICY tenant_isolation ON %s USING (tenant_id = public.app_current_tenant_id()) WITH CHECK (tenant_id = public.app_current_tenant_id())',
        v_full
    );
END;
$$;

-- Helper to attach append-only trigger
CREATE OR REPLACE PROCEDURE public.app_make_append_only(p_schema TEXT, p_table TEXT)
LANGUAGE plpgsql
AS $$
DECLARE
    v_full TEXT := format('%I.%I', p_schema, p_table);
    v_trg TEXT := format('trg_%s_append_only', p_table);
BEGIN
    EXECUTE format('DROP TRIGGER IF EXISTS %I ON %s', v_trg, v_full);
    EXECUTE format(
        'CREATE TRIGGER %I BEFORE UPDATE OR DELETE ON %s FOR EACH ROW EXECUTE FUNCTION public.app_prevent_mutation()',
        v_trg, v_full
    );
END;
$$;
