-- Kaveri Auto Works — Schema v2 (Draft DDL for Review)
-- File 5/6: Receiving (GRN Header/Line), QMS (Inspections, Measurements, NCR, RTV),
--           Service Entry Sheets (SES Header/Line), AP Invoices, Holds, and Payments.

-- ============================================================================
-- erp: Goods Receipts (GRN) — Header / Line Split
-- ============================================================================

CREATE TABLE erp.goods_receipts (
    id                  text PRIMARY KEY,
    grn_no              text NOT NULL UNIQUE,
    plant_id            text NOT NULL REFERENCES mdm.plants(id),
    supplier_id         text NOT NULL REFERENCES erp.suppliers(id),
    delivery_challan_no text,
    asn_no              text,
    carrier_name        text,
    vehicle_no          text,
    received_on         date NOT NULL,
    posting_date        date NOT NULL,
    received_by         text NOT NULL,
    movement_type       text NOT NULL DEFAULT '101' CHECK (movement_type IN ('101', '102', '122')),
    reverses_grn_id     text REFERENCES erp.goods_receipts(id),
    status              text NOT NULL DEFAULT 'POSTED' CHECK (status IN ('POSTED', 'REVERSED')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    CHECK (reverses_grn_id IS NULL OR reverses_grn_id <> id)
);

CREATE TABLE erp.goods_receipt_lines (
    id                  text PRIMARY KEY,
    grn_id              text NOT NULL REFERENCES erp.goods_receipts(id),
    line_no             integer NOT NULL CHECK (line_no > 0),
    po_line_id          text NOT NULL REFERENCES erp.po_lines(id),
    storage_location_id text NOT NULL REFERENCES mdm.storage_locations(id),
    batch_no            text,
    quantity            numeric(20,4) NOT NULL CHECK (quantity > 0),
    uom                 text NOT NULL CHECK (uom IN ('EA', 'KG', 'L', 'M', 'SET')),
    stock_status        text NOT NULL DEFAULT 'QUALITY_INSPECTION' CHECK (stock_status IN ('UNRESTRICTED', 'QUALITY_INSPECTION', 'BLOCKED')),
    reverses_line_id    text REFERENCES erp.goods_receipt_lines(id),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    UNIQUE (grn_id, line_no),
    CHECK (reverses_line_id IS NULL OR reverses_line_id <> id)
);

-- ============================================================================
-- qms: Quality Management (5 tables)
-- ============================================================================

-- UNIQUE(receipt_id) removed deliberately to support re-inspection & split lots.
CREATE TABLE qms.inspections (
    id                  text PRIMARY KEY,
    inspection_lot_no   text NOT NULL UNIQUE,
    receipt_line_id     text NOT NULL REFERENCES erp.goods_receipt_lines(id),
    batch_no            text,
    inspection_type     text NOT NULL DEFAULT 'INCOMING' CHECK (inspection_type IN ('INCOMING', 'RE_INSPECTION', 'AUDIT')),
    inspected_on        date NOT NULL,
    inspected_quantity  numeric(20,4) NOT NULL CHECK (inspected_quantity > 0),
    accepted_quantity   numeric(20,4) NOT NULL CHECK (accepted_quantity >= 0),
    rejected_quantity   numeric(20,4) NOT NULL CHECK (rejected_quantity >= 0),
    sample_quantity     numeric(20,4) CHECK (sample_quantity IS NULL OR (sample_quantity > 0 AND sample_quantity <= inspected_quantity)),
    disposition         text NOT NULL CHECK (disposition IN ('PENDING', 'ACCEPT', 'REJECT', 'USE_AS_IS', 'REWORK', 'SORT')),
    defect_code         text,
    reason              text NOT NULL,
    approved_by         text NOT NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    CHECK (accepted_quantity + rejected_quantity = inspected_quantity)
);

CREATE TABLE qms.inspection_measurements (
    id                  text PRIMARY KEY,
    inspection_id       text NOT NULL REFERENCES qms.inspections(id),
    characteristic_name text NOT NULL,
    spec_min            numeric(20,6),
    spec_max            numeric(20,6),
    uom                 text,
    measured_value      numeric(20,6) NOT NULL,
    result              text NOT NULL CHECK (result IN ('PASS', 'FAIL')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system'
);

CREATE TABLE qms.non_conformance_reports (
    id                  text PRIMARY KEY,
    ncr_no              text NOT NULL UNIQUE,
    plant_id            text NOT NULL REFERENCES mdm.plants(id),
    supplier_id         text REFERENCES erp.suppliers(id),
    inspection_id       text REFERENCES qms.inspections(id),
    item_id             text NOT NULL REFERENCES mdm.items(id),
    batch_no            text,
    severity            text NOT NULL CHECK (severity IN ('MINOR', 'MAJOR', 'CRITICAL')),
    defect_description  text NOT NULL,
    root_cause          text,
    disposition         text NOT NULL CHECK (disposition IN ('RTV', 'REWORK', 'SCRAP', 'CONCESSION')),
    status              text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'CONTAINED', 'CAPA_PENDING', 'CLOSED')),
    opened_on           date NOT NULL,
    closed_on           date,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    CHECK (closed_on IS NULL OR closed_on >= opened_on)
);

CREATE TABLE qms.replacement_requests (
    id                  text PRIMARY KEY,
    rma_no              text NOT NULL UNIQUE,
    inspection_id       text NOT NULL REFERENCES qms.inspections(id),
    ncr_id              text REFERENCES qms.non_conformance_reports(id),
    notice_on           date NOT NULL,
    due_on              date NOT NULL,
    requested_quantity  numeric(20,4) NOT NULL CHECK (requested_quantity > 0),
    disposition_type    text NOT NULL DEFAULT 'REPLACE' CHECK (disposition_type IN ('REPLACE', 'RETURN_FOR_CREDIT')),
    return_shipment_ref text,
    status              text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'PART_FULFILLED', 'FULFILLED', 'CANCELLED')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    CHECK (due_on >= notice_on)
);

CREATE TABLE qms.replacement_receipts (
    request_id      text NOT NULL REFERENCES qms.replacement_requests(id),
    receipt_line_id text PRIMARY KEY REFERENCES erp.goods_receipt_lines(id),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system'
);

-- ============================================================================
-- erp: Service Entry Sheets (SES) — Header / Line Split
-- ============================================================================

CREATE TABLE erp.service_entries (
    id                  text PRIMARY KEY,
    ses_no              text NOT NULL UNIQUE,
    po_id               text NOT NULL REFERENCES erp.purchase_orders(id),
    work_order_id       text REFERENCES eam.work_orders(id),
    sow_id              text REFERENCES clm.statements_of_work(id),
    service_period_from date NOT NULL,
    service_period_to   date NOT NULL,
    accepted_on         date NOT NULL,
    approved_by         text NOT NULL,
    status              text NOT NULL DEFAULT 'ACCEPTED' CHECK (status IN ('DRAFT', 'ACCEPTED', 'REVERSED')),
    reverses_ses_id     text REFERENCES erp.service_entries(id),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    CHECK (service_period_to >= service_period_from),
    CHECK (reverses_ses_id IS NULL OR reverses_ses_id <> id)
);

CREATE TABLE erp.service_entry_lines (
    id                  text PRIMARY KEY,
    ses_id              text NOT NULL REFERENCES erp.service_entries(id),
    line_no             integer NOT NULL CHECK (line_no > 0),
    po_line_id          text NOT NULL REFERENCES erp.po_lines(id),
    completion_id       text REFERENCES eam.completions(id),
    sow_line_id         text REFERENCES clm.sow_lines(id),
    accepted_quantity   numeric(12,4) NOT NULL CHECK (accepted_quantity > 0),
    uom                 text NOT NULL CHECK (uom IN ('HOUR', 'DAY', 'JOB', 'EA')),
    unit_price          numeric(20,4) NOT NULL CHECK (unit_price >= 0),
    line_amount         numeric(20,2) NOT NULL CHECK (line_amount >= 0),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    UNIQUE (ses_id, line_no),
    CHECK (line_amount = round(accepted_quantity * unit_price, 2))
);

-- ============================================================================
-- erp: Accounts Payable — Invoices (Multi-PO), 3-Way Match Lines, Holds, Payments
-- ============================================================================

CREATE TABLE erp.invoices (
    id                   text PRIMARY KEY,
    company_id           text NOT NULL REFERENCES mdm.companies(id),
    supplier_id          text NOT NULL REFERENCES erp.suppliers(id),
    po_id                text REFERENCES erp.purchase_orders(id), -- nullable: allows multi-PO consolidated invoices
    invoice_no           text NOT NULL,
    invoice_type         text NOT NULL DEFAULT 'STANDARD' CHECK (invoice_type IN ('STANDARD', 'DEBIT_MEMO', 'PROFORMA', 'REVERSAL')),
    reverses_invoice_id  text REFERENCES erp.invoices(id),
    invoice_on           date NOT NULL,
    received_on          date NOT NULL,
    due_on               date,
    currency             text NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    subtotal             numeric(20,2) NOT NULL CHECK (subtotal >= 0),
    discount_amount      numeric(20,2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    freight_amount       numeric(20,2) NOT NULL DEFAULT 0 CHECK (freight_amount >= 0),
    tax_amount           numeric(20,2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    total                numeric(20,2) NOT NULL CHECK (total >= 0),
    submission_channel   text NOT NULL CHECK (submission_channel IN ('EMAIL', 'PORTAL', 'EDI')),
    status               text NOT NULL CHECK (status IN ('RECEIVED', 'MATCHED', 'APPROVED', 'HELD', 'PART_PAID', 'PAID', 'REVERSED')),
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now(),
    created_by           text NOT NULL DEFAULT 'system',
    updated_by           text NOT NULL DEFAULT 'system',
    UNIQUE (supplier_id, invoice_no),
    CHECK (received_on >= invoice_on),
    CHECK (due_on IS NULL OR due_on >= invoice_on),
    CHECK (reverses_invoice_id IS NULL OR reverses_invoice_id <> id),
    CHECK (total = subtotal - discount_amount + freight_amount + tax_amount)
);

CREATE TABLE erp.invoice_lines (
    id                    text PRIMARY KEY,
    invoice_id            text NOT NULL REFERENCES erp.invoices(id),
    line_no               integer NOT NULL CHECK (line_no > 0),
    po_line_id            text NOT NULL REFERENCES erp.po_lines(id),
    receipt_line_id       text REFERENCES erp.goods_receipt_lines(id),       -- 3-way match (goods)
    service_entry_line_id text REFERENCES erp.service_entry_lines(id),       -- 3-way match (services)
    item_id               text NOT NULL REFERENCES mdm.items(id),
    hsn_sac_code          text,
    tax_code_id           text REFERENCES mdm.tax_codes(id),
    quantity              numeric(20,4) NOT NULL CHECK (quantity > 0),
    unit_price            numeric(20,4) NOT NULL CHECK (unit_price >= 0),
    tax_amount            numeric(20,2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    line_total            numeric(20,2) NOT NULL CHECK (line_total >= 0),
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    created_by            text NOT NULL DEFAULT 'system',
    updated_by            text NOT NULL DEFAULT 'system',
    UNIQUE (invoice_id, line_no),
    CHECK (line_total = round(quantity * unit_price, 2) + tax_amount)
);

CREATE TABLE erp.invoice_holds (
    id              text PRIMARY KEY,
    invoice_id      text NOT NULL REFERENCES erp.invoices(id),
    invoice_line_id text REFERENCES erp.invoice_lines(id),
    hold_type       text NOT NULL CHECK (hold_type IN ('PRICE_VARIANCE', 'QTY_VARIANCE', 'NO_GRN', 'QUALITY_BLOCK', 'TAX_MISMATCH', 'DUPLICATE_SUSPECT', 'CONTRACT_DISPUTE')),
    amount          numeric(20,2) NOT NULL CHECK (amount > 0),
    reason          text NOT NULL,
    placed_on       date NOT NULL,
    placed_by       text NOT NULL,
    released_on     date,
    released_by     text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    CHECK (released_on IS NULL OR released_on >= placed_on)
);

CREATE TABLE erp.payments (
    id                    text PRIMARY KEY,
    payment_no            text NOT NULL UNIQUE,
    company_id            text NOT NULL REFERENCES mdm.companies(id),
    supplier_id           text NOT NULL REFERENCES erp.suppliers(id),
    paid_on               date NOT NULL,
    payment_method        text NOT NULL DEFAULT 'NEFT' CHECK (payment_method IN ('NEFT', 'RTGS', 'IMPS', 'WIRE', 'CHEQUE')),
    bank_reference_utr    text,
    currency              text NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    gross_amount          numeric(20,2) NOT NULL CHECK (gross_amount > 0),
    tds_withheld_amount   numeric(20,2) NOT NULL DEFAULT 0 CHECK (tds_withheld_amount >= 0),
    net_amount            numeric(20,2) NOT NULL CHECK (net_amount > 0),
    status                text NOT NULL DEFAULT 'POSTED' CHECK (status IN ('POSTED', 'VOIDED', 'REVERSED')),
    reverses_payment_id   text REFERENCES erp.payments(id),
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    created_by            text NOT NULL DEFAULT 'system',
    updated_by            text NOT NULL DEFAULT 'system',
    CHECK (net_amount = gross_amount - tds_withheld_amount),
    CHECK (reverses_payment_id IS NULL OR reverses_payment_id <> id)
);

CREATE TABLE erp.payment_applications (
    id              text PRIMARY KEY,
    payment_id      text NOT NULL REFERENCES erp.payments(id),
    invoice_id      text NOT NULL REFERENCES erp.invoices(id),
    applied_on      date NOT NULL,
    amount          numeric(20,2) NOT NULL CHECK (amount > 0),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system'
);

CREATE INDEX grn_lines_po_line_idx ON erp.goods_receipt_lines (po_line_id);
CREATE INDEX inspections_receipt_line_idx ON qms.inspections (receipt_line_id);
CREATE INDEX ncr_inspection_idx ON qms.non_conformance_reports (inspection_id);
CREATE INDEX ses_po_idx ON erp.service_entries (po_id);
CREATE INDEX ses_lines_po_line_idx ON erp.service_entry_lines (po_line_id);
CREATE INDEX invoices_supplier_idx ON erp.invoices (supplier_id);
CREATE INDEX invoices_po_idx ON erp.invoices (po_id);
CREATE INDEX invoice_lines_po_line_idx ON erp.invoice_lines (po_line_id);
CREATE INDEX invoice_lines_grn_line_idx ON erp.invoice_lines (receipt_line_id);
CREATE INDEX invoice_lines_ses_line_idx ON erp.invoice_lines (service_entry_line_id);
CREATE INDEX payment_apps_invoice_idx ON erp.payment_applications (invoice_id);
