-- Kaveri Auto Works — Schema v2 (Draft DDL for Review)
-- File 6/6: Recovery (Claims, Settlements, Credit Notes Header/Line, Applications) and DMS.

-- ============================================================================
-- erp: Recovery — Claims, Settlements, Credit Notes (5 tables)
-- ============================================================================

CREATE TABLE erp.claims (
    id                  text PRIMARY KEY,
    claim_no            text NOT NULL UNIQUE,
    contract_version_id text NOT NULL REFERENCES clm.contract_versions(id),
    supplier_id         text NOT NULL REFERENCES erp.suppliers(id),
    ncr_id              text REFERENCES qms.non_conformance_reports(id),
    work_order_id       text REFERENCES eam.work_orders(id),
    claim_kind          text NOT NULL CHECK (claim_kind IN ('REBATE', 'WARRANTY', 'QUALITY', 'SERVICE')),
    period_from         date NOT NULL,
    period_to           date NOT NULL,
    opened_on           date NOT NULL,
    owner_id            text,
    description         text,
    claimed_amount      numeric(20,2) NOT NULL CHECK (claimed_amount > 0),
    approved_amount     numeric(20,2) CHECK (approved_amount IS NULL OR (approved_amount >= 0 AND approved_amount <= claimed_amount)),
    status              text NOT NULL CHECK (status IN ('OPEN', 'APPROVED', 'DISPUTED', 'CLOSED')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    CHECK (period_to > period_from)
);

CREATE TABLE erp.settlement_agreements (
    id              text PRIMARY KEY,
    settlement_no   text NOT NULL UNIQUE,
    claim_id        text NOT NULL REFERENCES erp.claims(id),
    agreed_on       date NOT NULL,
    agreed_amount   numeric(20,2) NOT NULL CHECK (agreed_amount > 0),
    approved_by     text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system'
);

CREATE TABLE erp.credit_notes (
    id                  text PRIMARY KEY,
    credit_note_no      text NOT NULL UNIQUE,
    company_id          text NOT NULL REFERENCES mdm.companies(id),
    supplier_id         text NOT NULL REFERENCES erp.suppliers(id),
    settlement_id       text REFERENCES erp.settlement_agreements(id),
    reverses_credit_id  text REFERENCES erp.credit_notes(id),
    issued_on           date NOT NULL,
    currency            text NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    subtotal            numeric(20,2) NOT NULL CHECK (subtotal >= 0),
    tax_amount          numeric(20,2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    total               numeric(20,2) NOT NULL CHECK (total > 0),
    reason              text NOT NULL,
    status              text NOT NULL DEFAULT 'ISSUED' CHECK (status IN ('ISSUED', 'PART_APPLIED', 'APPLIED', 'REVERSED')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    CHECK (total = subtotal + tax_amount),
    CHECK (reverses_credit_id IS NULL OR reverses_credit_id <> id)
);

CREATE TABLE erp.credit_note_lines (
    id              text PRIMARY KEY,
    credit_note_id  text NOT NULL REFERENCES erp.credit_notes(id),
    line_no         integer NOT NULL CHECK (line_no > 0),
    invoice_line_id text REFERENCES erp.invoice_lines(id),
    item_id         text REFERENCES mdm.items(id),
    tax_code_id     text REFERENCES mdm.tax_codes(id),
    quantity        numeric(20,4) CHECK (quantity IS NULL OR quantity > 0),
    unit_price      numeric(20,4) CHECK (unit_price IS NULL OR unit_price >= 0),
    tax_amount      numeric(20,2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    line_total      numeric(20,2) NOT NULL CHECK (line_total >= 0),
    reason          text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    UNIQUE (credit_note_id, line_no)
);

CREATE TABLE erp.credit_applications (
    id              text PRIMARY KEY,
    credit_id       text NOT NULL REFERENCES erp.credit_notes(id),
    invoice_id      text NOT NULL REFERENCES erp.invoices(id),
    applied_on      date NOT NULL,
    amount          numeric(20,2) NOT NULL CHECK (amount > 0),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system'
);

-- ============================================================================
-- dms: Document Management System (4 tables) — zero FK into control.*
-- ============================================================================

CREATE TABLE dms.documents (
    id              text PRIMARY KEY,
    logical_key     text NOT NULL,
    version_no      integer NOT NULL CHECK (version_no > 0),
    document_type   text NOT NULL,
    title           text NOT NULL,
    file_name       text NOT NULL,
    source_system   text NOT NULL CHECK (source_system IN ('ERP', 'CLM', 'QMS', 'EAM', 'WFM', 'PP', 'DMS')),
    classification  text NOT NULL DEFAULT 'INTERNAL' CHECK (classification IN ('PUBLIC', 'INTERNAL', 'CONFIDENTIAL')),
    media_type      text NOT NULL CHECK (media_type IN ('application/pdf', 'message/rfc822', 'text/csv')),
    relative_path   text NOT NULL UNIQUE,
    sha256          text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    size_bytes      bigint NOT NULL CHECK (size_bytes > 0),
    status          text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('DRAFT', 'ACTIVE', 'SUPERSEDED', 'ARCHIVED')),
    issued_on       date NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    UNIQUE (logical_key, version_no)
);

CREATE TABLE dms.document_links (
    document_id     text NOT NULL REFERENCES dms.documents(id),
    target_kind     text NOT NULL CHECK (target_kind IN (
        'CONTRACT_VERSION', 'SOW', 'PRODUCTION_PLAN', 'PRODUCTION_ORDER',
        'PR', 'PO', 'GRN', 'INSPECTION', 'NCR', 'REPLACEMENT',
        'INVOICE', 'WORK_ORDER', 'ASSET', 'TIME_ENTRY', 'SES',
        'CLAIM', 'CREDIT', 'SETTLEMENT', 'SCORECARD', 'EMAIL'
    )),
    target_id       text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (document_id, target_kind, target_id)
);

CREATE TABLE dms.emails (
    id                text PRIMARY KEY,
    document_id       text NOT NULL UNIQUE REFERENCES dms.documents(id),
    message_id_header text UNIQUE,
    direction         text NOT NULL DEFAULT 'INBOUND' CHECK (direction IN ('INBOUND', 'OUTBOUND')),
    sender            text NOT NULL,
    recipient         text NOT NULL,
    subject           text NOT NULL,
    sent_at           timestamptz NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    created_by        text NOT NULL DEFAULT 'system',
    updated_by        text NOT NULL DEFAULT 'system'
);

CREATE TABLE dms.email_attachments (
    email_id        text NOT NULL REFERENCES dms.emails(id),
    document_id     text NOT NULL REFERENCES dms.documents(id),
    file_name       text NOT NULL,
    part_index      integer NOT NULL DEFAULT 1 CHECK (part_index > 0),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (email_id, document_id)
);

CREATE INDEX claims_supplier_idx ON erp.claims (supplier_id);
CREATE INDEX claims_ncr_idx ON erp.claims (ncr_id);
CREATE INDEX credit_notes_settlement_idx ON erp.credit_notes (settlement_id);
CREATE INDEX credit_apps_invoice_idx ON erp.credit_applications (invoice_id);
CREATE INDEX dms_link_target_idx ON dms.document_links (target_kind, target_id);
