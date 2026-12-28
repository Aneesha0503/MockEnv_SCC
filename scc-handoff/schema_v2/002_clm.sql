-- Kaveri Auto Works — Schema v2 (Draft DDL for Review)
-- File 2/6: Suppliers, CLM (Contracts & Statements of Work), and AVL / Scorecards.

-- ============================================================================
-- erp: Supplier Master (part 1 — before CLM)
-- ============================================================================

CREATE TABLE erp.suppliers (
    id                    text PRIMARY KEY,
    vendor_code           text NOT NULL UNIQUE,
    name                  text NOT NULL,
    legal_name            text NOT NULL,
    category              text NOT NULL CHECK (category IN ('GOODS', 'SERVICES', 'BOTH')),
    gstin                 text CHECK (gstin IS NULL OR length(gstin) = 15),
    pan                   text CHECK (pan IS NULL OR pan ~ '^[A-Z]{5}[0-9]{4}[A-Z]$'),
    email                 text NOT NULL,
    website               text,
    payment_terms         text NOT NULL DEFAULT 'NET30',
    currency              text NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    qualification_status  text NOT NULL DEFAULT 'APPROVED' CHECK (qualification_status IN ('PROSPECT', 'PROBATION', 'APPROVED', 'BLOCKED')),
    active                boolean NOT NULL DEFAULT true,
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    created_by            text NOT NULL DEFAULT 'system',
    updated_by            text NOT NULL DEFAULT 'system'
);

CREATE TABLE erp.supplier_sites (
    id              text PRIMARY KEY,
    supplier_id     text NOT NULL REFERENCES erp.suppliers(id),
    site_code       text NOT NULL,
    site_type       text NOT NULL CHECK (site_type IN ('SHIP_FROM', 'REMIT_TO', 'REGISTERED')),
    address         text NOT NULL,
    city            text NOT NULL,
    state_code      text NOT NULL CHECK (length(state_code) = 2),
    postal_code     text NOT NULL,
    gstin           text CHECK (gstin IS NULL OR length(gstin) = 15),
    gln             text UNIQUE, -- Ship-from / facility GLN
    active          boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    UNIQUE (supplier_id, site_code)
);

CREATE TABLE erp.supplier_scorecards (
    id              text PRIMARY KEY,
    supplier_id     text NOT NULL REFERENCES erp.suppliers(id),
    plant_id        text NOT NULL REFERENCES mdm.plants(id),
    period_from     date NOT NULL,
    period_to       date NOT NULL,
    quality_ppm     numeric(12,2) NOT NULL CHECK (quality_ppm >= 0),
    otd_pct         numeric(5,2) NOT NULL CHECK (otd_pct >= 0 AND otd_pct <= 100),
    overall_rating  text NOT NULL CHECK (overall_rating IN ('A', 'B', 'C', 'D')),
    evaluated_on    date NOT NULL,
    evaluated_by    text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    CHECK (period_to > period_from),
    UNIQUE (supplier_id, plant_id, period_from, period_to)
);

-- ============================================================================
-- clm: Contracts, Versions, Lines, and Statements of Work (6 tables)
-- ============================================================================

CREATE TABLE clm.contracts (
    id                       text PRIMARY KEY,
    contract_no              text NOT NULL UNIQUE,
    company_id               text NOT NULL REFERENCES mdm.companies(id),
    supplier_id              text NOT NULL REFERENCES erp.suppliers(id),
    plant_id                 text NOT NULL REFERENCES mdm.plants(id),
    title                    text NOT NULL,
    kind                     text NOT NULL CHECK (kind IN ('SUPPLY', 'SERVICES', 'REBATE', 'MSA')),
    currency                 text NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    payment_terms            text NOT NULL DEFAULT 'NET30',
    incoterms                text,
    starts_on                date NOT NULL,
    ends_on                  date NOT NULL,
    renewal_type             text NOT NULL DEFAULT 'NONE' CHECK (renewal_type IN ('AUTO', 'MANUAL', 'NONE')),
    termination_notice_days  integer CHECK (termination_notice_days IS NULL OR termination_notice_days >= 0),
    status                   text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('DRAFT', 'ACTIVE', 'EXPIRED', 'TERMINATED')),
    created_at               timestamptz NOT NULL DEFAULT now(),
    updated_at               timestamptz NOT NULL DEFAULT now(),
    created_by               text NOT NULL DEFAULT 'system',
    updated_by               text NOT NULL DEFAULT 'system',
    CHECK (ends_on > starts_on)
);

CREATE TABLE clm.contract_versions (
    id                  text PRIMARY KEY,
    contract_id         text NOT NULL REFERENCES clm.contracts(id),
    version_no          integer NOT NULL CHECK (version_no > 0),
    executed_on         date NOT NULL,
    effective_from      date NOT NULL,
    effective_to        date,
    predecessor_id      text REFERENCES clm.contract_versions(id),
    signatory_internal  text,
    signatory_supplier  text,
    change_summary      text,
    status              text NOT NULL CHECK (status IN ('EXECUTED', 'SUPERSEDED')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    UNIQUE (contract_id, version_no),
    CHECK (effective_to IS NULL OR effective_to > effective_from),
    CHECK (predecessor_id IS NULL OR predecessor_id <> id)
);

-- Private generator input; excluded entirely from public source APIs.
CREATE TABLE control.contract_facts (
    version_id           text PRIMARY KEY REFERENCES clm.contract_versions(id),
    template_version_id  text NOT NULL REFERENCES control.template_versions(id),
    facts                jsonb NOT NULL CHECK (jsonb_typeof(facts) = 'object'),
    facts_sha256         text NOT NULL CHECK (facts_sha256 ~ '^[0-9a-f]{64}$')
);

CREATE TABLE clm.contract_lines (
    id                   text PRIMARY KEY,
    contract_version_id  text NOT NULL REFERENCES clm.contract_versions(id),
    line_no              integer NOT NULL CHECK (line_no > 0),
    item_id              text NOT NULL REFERENCES mdm.items(id),
    uom                  text NOT NULL CHECK (uom IN ('EA', 'KG', 'L', 'M', 'SET', 'HOUR', 'JOB')),
    contract_price       numeric(20,4) NOT NULL CHECK (contract_price >= 0),
    moq                  numeric(20,4) CHECK (moq IS NULL OR moq > 0),
    lead_time_days       integer CHECK (lead_time_days IS NULL OR lead_time_days >= 0),
    price_valid_from     date NOT NULL,
    price_valid_to       date,
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    created_by           text NOT NULL DEFAULT 'system',
    updated_by           text NOT NULL DEFAULT 'system',
    UNIQUE (contract_version_id, line_no),
    CHECK (price_valid_to IS NULL OR price_valid_to > price_valid_from)
);

CREATE TABLE clm.statements_of_work (
    id                   text PRIMARY KEY,
    sow_no               text NOT NULL UNIQUE,
    parent_contract_id   text NOT NULL REFERENCES clm.contracts(id),
    contract_version_id  text NOT NULL REFERENCES clm.contract_versions(id),
    supplier_id          text NOT NULL REFERENCES erp.suppliers(id),
    plant_id             text NOT NULL REFERENCES mdm.plants(id),
    title                text NOT NULL,
    scope_summary        text,
    pricing_model        text NOT NULL CHECK (pricing_model IN ('T_AND_M', 'FIXED_PRICE', 'MILESTONE', 'UNIT_RATE')),
    currency             text NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    cap_amount           numeric(20,2) NOT NULL CHECK (cap_amount > 0),
    effective_from       date NOT NULL,
    effective_to         date NOT NULL,
    status               text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('DRAFT', 'ACTIVE', 'COMPLETED', 'CLOSED', 'CANCELLED')),
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    created_by           text NOT NULL DEFAULT 'system',
    updated_by           text NOT NULL DEFAULT 'system',
    CHECK (effective_to > effective_from)
);

CREATE TABLE clm.sow_lines (
    id                   text PRIMARY KEY,
    sow_id               text NOT NULL REFERENCES clm.statements_of_work(id),
    line_no              integer NOT NULL CHECK (line_no > 0),
    line_kind            text NOT NULL CHECK (line_kind IN ('ROLE_RATE', 'MILESTONE', 'DELIVERABLE')),
    item_id              text REFERENCES mdm.items(id),
    role_name            text,
    description          text NOT NULL,
    planned_qty          numeric(20,4) CHECK (planned_qty IS NULL OR planned_qty > 0),
    uom                  text CHECK (uom IS NULL OR uom IN ('HOUR', 'DAY', 'JOB', 'EA')),
    unit_rate            numeric(20,4) CHECK (unit_rate IS NULL OR unit_rate >= 0),
    milestone_amount     numeric(20,2) CHECK (milestone_amount IS NULL OR milestone_amount >= 0),
    due_on               date,
    acceptance_criteria  text,
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    created_by           text NOT NULL DEFAULT 'system',
    updated_by           text NOT NULL DEFAULT 'system',
    UNIQUE (sow_id, line_no)
);

CREATE TABLE clm.contract_status_history (
    id                   text PRIMARY KEY,
    contract_version_id  text NOT NULL REFERENCES clm.contract_versions(id),
    from_status          text,
    to_status            text NOT NULL CHECK (to_status IN ('DRAFT', 'EXECUTED', 'SUPERSEDED', 'TERMINATED')),
    changed_on           timestamptz NOT NULL DEFAULT now(),
    changed_by           text NOT NULL,
    reason               text
);

-- ============================================================================
-- erp: Approved Vendor List (AVL) & Sourcing Quota
-- ============================================================================

CREATE TABLE erp.approved_suppliers (
    id                    text PRIMARY KEY,
    plant_id              text NOT NULL REFERENCES mdm.plants(id),
    item_id               text NOT NULL REFERENCES mdm.items(id),
    supplier_id           text NOT NULL REFERENCES erp.suppliers(id),
    supplier_site_id      text REFERENCES erp.supplier_sites(id),
    supplier_mpn          text, -- Supplier Manufacturer Part Number (e.g., BP-778, SC-220, EL-900)
    contract_version_id   text REFERENCES clm.contract_versions(id),
    qualification_status  text NOT NULL CHECK (qualification_status IN ('APPROVED', 'CONDITIONAL', 'BLOCKED')),
    quota_pct             numeric(5,2) NOT NULL DEFAULT 100.00 CHECK (quota_pct >= 0 AND quota_pct <= 100),
    lead_time_days        integer NOT NULL CHECK (lead_time_days >= 0),
    moq                   numeric(20,4) CHECK (moq IS NULL OR moq > 0),
    preferred_rank        integer NOT NULL DEFAULT 1 CHECK (preferred_rank > 0),
    effective_from        date NOT NULL,
    effective_to          date,
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    created_by            text NOT NULL DEFAULT 'system',
    updated_by            text NOT NULL DEFAULT 'system',
    CHECK (effective_to IS NULL OR effective_to > effective_from),
    UNIQUE (plant_id, item_id, supplier_id, effective_from)
);

CREATE INDEX supplier_sites_supplier_idx ON erp.supplier_sites (supplier_id);
CREATE INDEX contracts_supplier_idx ON clm.contracts (supplier_id);
CREATE INDEX contract_versions_effective_idx ON clm.contract_versions (contract_id, effective_from);
CREATE INDEX contract_lines_item_idx ON clm.contract_lines (item_id);
CREATE INDEX sow_contract_idx ON clm.statements_of_work (parent_contract_id);
CREATE INDEX sow_supplier_idx ON clm.statements_of_work (supplier_id);
CREATE INDEX avl_plant_item_idx ON erp.approved_suppliers (plant_id, item_id);
