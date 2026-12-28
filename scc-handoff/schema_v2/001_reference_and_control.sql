-- Kaveri Auto Works — Schema v2 (Draft DDL for Review)
-- File 1/6: Schemas, reference master data, and isolated control tables.
-- PostgreSQL 15+ compatible. Never run against production.

CREATE SCHEMA IF NOT EXISTS mdm;
CREATE SCHEMA IF NOT EXISTS pp;
CREATE SCHEMA IF NOT EXISTS clm;
CREATE SCHEMA IF NOT EXISTS erp;
CREATE SCHEMA IF NOT EXISTS qms;
CREATE SCHEMA IF NOT EXISTS eam;
CREATE SCHEMA IF NOT EXISTS wfm;
CREATE SCHEMA IF NOT EXISTS dms;
CREATE SCHEMA IF NOT EXISTS control;

-- ============================================================================
-- mdm: Master Data Management (7 tables)
-- ============================================================================

CREATE TABLE mdm.companies (
    id              text PRIMARY KEY,
    company_code    text NOT NULL UNIQUE,
    legal_name      text NOT NULL,
    pan             text NOT NULL CHECK (pan ~ '^[A-Z]{5}[0-9]{4}[A-Z]$'),
    base_currency   text NOT NULL DEFAULT 'INR' CHECK (base_currency = 'INR'),
    country_code    text NOT NULL DEFAULT 'IN' CHECK (length(country_code) = 2),
    active          boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system'
);

CREATE TABLE mdm.plants (
    id              text PRIMARY KEY,
    company_id      text NOT NULL REFERENCES mdm.companies(id),
    code            text NOT NULL UNIQUE,
    name            text NOT NULL,
    plant_type      text NOT NULL CHECK (plant_type IN ('ASSEMBLY', 'POWERTRAIN', 'STAMPING', 'WAREHOUSE')),
    city            text NOT NULL,
    state_code      text NOT NULL CHECK (length(state_code) = 2),
    gstin           text NOT NULL UNIQUE CHECK (length(gstin) = 15),
    plant_gln       text UNIQUE, -- Plant/GLN (GS1 Global Location Number or internal GLN code)
    address         text NOT NULL,
    active          boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system'
);

CREATE TABLE mdm.storage_locations (
    id              text PRIMARY KEY,
    plant_id        text NOT NULL REFERENCES mdm.plants(id),
    code            text NOT NULL,
    name            text NOT NULL,
    location_type   text NOT NULL CHECK (location_type IN ('RAW_STORE', 'RECEIVING', 'QA_HOLD', 'BLOCKED', 'MRO_STORE', 'LINE_SIDE')),
    active          boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    UNIQUE (plant_id, code)
);

CREATE TABLE mdm.cost_centers (
    id              text PRIMARY KEY,
    company_id      text NOT NULL REFERENCES mdm.companies(id),
    plant_id        text NOT NULL REFERENCES mdm.plants(id),
    code            text NOT NULL UNIQUE,
    name            text NOT NULL,
    department      text NOT NULL CHECK (department IN ('PRODUCTION', 'MAINTENANCE', 'QUALITY', 'FACILITIES', 'PROCUREMENT', 'ADMIN')),
    active          boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system'
);

CREATE TABLE mdm.items (
    id                text PRIMARY KEY,
    oem_number        text NOT NULL UNIQUE, -- OEM Part Number (e.g. 7A12345, 9B56789, WH334455)
    revision          text NOT NULL DEFAULT 'A',
    name              text NOT NULL,
    description       text,
    kind              text NOT NULL CHECK (kind IN ('GOODS', 'SERVICE')),
    material_type     text NOT NULL CHECK (material_type IN ('RAW', 'COMPONENT', 'SEMI_FINISHED', 'FINISHED_GOOD', 'MRO', 'SERVICE')),
    procurement_type  text CHECK (procurement_type IN ('MAKE', 'BUY')),
    material_group    text NOT NULL,
    hsn_sac_code      text NOT NULL,
    base_uom          text NOT NULL CHECK (base_uom IN ('EA', 'KG', 'L', 'M', 'SET', 'HOUR', 'JOB')),
    lot_controlled    boolean NOT NULL DEFAULT false,
    serial_controlled boolean NOT NULL DEFAULT false,
    active            boolean NOT NULL DEFAULT true,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    created_by        text NOT NULL DEFAULT 'system',
    updated_by        text NOT NULL DEFAULT 'system',
    CHECK (
        (kind = 'GOODS' AND material_type <> 'SERVICE' AND procurement_type IN ('MAKE', 'BUY') AND base_uom IN ('EA', 'KG', 'L', 'M', 'SET'))
        OR
        (kind = 'SERVICE' AND material_type = 'SERVICE' AND procurement_type IS NULL AND base_uom IN ('HOUR', 'JOB'))
    )
);

CREATE TABLE mdm.uom_conversions (
    id              text PRIMARY KEY,
    item_id         text NOT NULL REFERENCES mdm.items(id),
    from_uom        text NOT NULL CHECK (from_uom IN ('EA', 'KG', 'L', 'M', 'SET', 'BOX', 'PALLET', 'HOUR', 'DAY', 'JOB')),
    to_uom          text NOT NULL CHECK (to_uom IN ('EA', 'KG', 'L', 'M', 'SET', 'HOUR', 'JOB')),
    factor          numeric(20,6) NOT NULL CHECK (factor > 0),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    UNIQUE (item_id, from_uom, to_uom),
    CHECK (from_uom <> to_uom)
);

CREATE TABLE mdm.tax_codes (
    id              text PRIMARY KEY,
    code            text NOT NULL UNIQUE,
    description     text NOT NULL,
    cgst_rate       numeric(6,3) NOT NULL CHECK (cgst_rate >= 0),
    sgst_rate       numeric(6,3) NOT NULL CHECK (sgst_rate >= 0),
    igst_rate       numeric(6,3) NOT NULL CHECK (igst_rate >= 0),
    effective_from  date NOT NULL,
    effective_to    date,
    active          boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    CHECK (effective_to IS NULL OR effective_to > effective_from)
);

-- Vehicle / Product Model & Variant master (e.g., Model X - Base, Model X - EV)
CREATE TABLE mdm.product_variants (
    id                text PRIMARY KEY,
    model_code        text NOT NULL,
    model_name        text NOT NULL,
    variant_code      text NOT NULL UNIQUE,
    variant_name      text NOT NULL,
    powertrain        text NOT NULL CHECK (powertrain IN ('ICE', 'EV', 'HYBRID', 'CNG', 'ALL')),
    finished_item_id  text REFERENCES mdm.items(id),
    active            boolean NOT NULL DEFAULT true,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    created_by        text NOT NULL DEFAULT 'system',
    updated_by        text NOT NULL DEFAULT 'system'
);

-- ============================================================================
-- control: Simulation / Mock Runtime Control (Isolated from public APIs)
-- ============================================================================

CREATE TABLE control.config_versions (
    id              text PRIMARY KEY,
    revision        integer NOT NULL UNIQUE CHECK (revision > 0),
    body            jsonb NOT NULL CHECK (jsonb_typeof(body) = 'object'),
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE control.template_versions (
    id              text PRIMARY KEY,
    template_key    text NOT NULL,
    version         integer NOT NULL CHECK (version > 0),
    content         text NOT NULL CHECK (length(content) > 0),
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (template_key, version)
);

CREATE TABLE control.runs (
    id              text PRIMARY KEY,
    epoch           integer NOT NULL UNIQUE CHECK (epoch > 0),
    config_id       text NOT NULL REFERENCES control.config_versions(id),
    seed            bigint NOT NULL,
    business_time   timestamptz NOT NULL,
    status          text NOT NULL CHECK (status IN ('INITIALIZING', 'READY', 'PAUSED', 'FAILED', 'ARCHIVED')),
    started_at      timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX one_current_run ON control.runs ((1))
    WHERE status IN ('INITIALIZING', 'READY', 'PAUSED');

CREATE TABLE control.source_changes (
    sequence        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    epoch           integer NOT NULL,
    resource        text NOT NULL,
    source_id       text NOT NULL,
    operation       text NOT NULL CHECK (operation IN ('UPSERT', 'DELETE')),
    changed_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX source_changes_cursor ON control.source_changes (epoch, sequence);

CREATE TABLE control.events (
    id              text PRIMARY KEY,
    run_id          text NOT NULL REFERENCES control.runs(id),
    event_key       text NOT NULL,
    event_type      text NOT NULL,
    due_at          timestamptz NOT NULL,
    config_id       text NOT NULL REFERENCES control.config_versions(id),
    payload         jsonb NOT NULL,
    status          text NOT NULL CHECK (status IN ('PENDING', 'RUNNING', 'SUCCEEDED', 'FAILED', 'CANCELLED')),
    attempts        integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    last_error      text,
    lease_until     timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    executed_at     timestamptz,
    UNIQUE (run_id, event_key)
);

CREATE INDEX event_due ON control.events (run_id, status, due_at);

CREATE TABLE control.event_actions (
    id              text PRIMARY KEY,
    event_id        text NOT NULL REFERENCES control.events(id),
    rule_key        text NOT NULL,
    config_id       text NOT NULL REFERENCES control.config_versions(id),
    action_type     text NOT NULL,
    result_id       text,
    status          text NOT NULL CHECK (status IN ('PENDING', 'RUNNING', 'SUCCEEDED', 'FAILED')),
    UNIQUE (event_id, rule_key, config_id, action_type)
);

-- Replaces dms.emails.source_event_id so business tables never reference control.*
CREATE TABLE control.event_links (
    event_id        text NOT NULL REFERENCES control.events(id),
    target_schema   text NOT NULL,
    target_table    text NOT NULL,
    target_id       text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (event_id, target_schema, target_table, target_id)
);

CREATE INDEX plants_company_idx ON mdm.plants (company_id);
CREATE INDEX cost_centers_plant_idx ON mdm.cost_centers (plant_id);
CREATE INDEX items_material_type_idx ON mdm.items (material_type);
