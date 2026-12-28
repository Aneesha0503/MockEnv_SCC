-- Kaveri Auto Works — Schema v2 (Draft DDL for Review)
-- File 4/6: EAM (Plant Maintenance), Procurement (PR -> PO), and WFM (Workforce).

-- ============================================================================
-- eam: Functional Locations, Assets, Work Orders, Downtime (6 tables)
-- ============================================================================

CREATE TABLE eam.functional_locations (
    id                  text PRIMARY KEY,
    plant_id            text NOT NULL REFERENCES mdm.plants(id),
    parent_location_id  text REFERENCES eam.functional_locations(id),
    code                text NOT NULL,
    name                text NOT NULL,
    level               text NOT NULL CHECK (level IN ('PLANT', 'SHOP', 'LINE', 'CELL')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    UNIQUE (plant_id, code),
    CHECK (parent_location_id IS NULL OR parent_location_id <> id)
);

CREATE TABLE eam.assets (
    id                      text PRIMARY KEY,
    asset_tag               text NOT NULL UNIQUE,
    plant_id                text NOT NULL REFERENCES mdm.plants(id),
    functional_location_id  text REFERENCES eam.functional_locations(id),
    parent_asset_id         text REFERENCES eam.assets(id),
    name                    text NOT NULL,
    serial_no               text,
    manufacturer            text,
    model                   text,
    criticality             text NOT NULL DEFAULT 'B' CHECK (criticality IN ('A', 'B', 'C')),
    commissioned_on         date NOT NULL,
    warranty_ends_on        date,
    status                  text NOT NULL DEFAULT 'OPERATIONAL' CHECK (status IN ('OPERATIONAL', 'UNDER_MAINTENANCE', 'DECOMMISSIONED')),
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now(),
    created_by              text NOT NULL DEFAULT 'system',
    updated_by              text NOT NULL DEFAULT 'system',
    CHECK (parent_asset_id IS NULL OR parent_asset_id <> id),
    CHECK (warranty_ends_on IS NULL OR warranty_ends_on >= commissioned_on)
);

CREATE TABLE eam.work_orders (
    id              text PRIMARY KEY,
    wo_no           text NOT NULL UNIQUE,
    asset_id        text NOT NULL REFERENCES eam.assets(id),
    sow_id          text REFERENCES clm.statements_of_work(id),
    supplier_id     text REFERENCES erp.suppliers(id),
    wo_type         text NOT NULL CHECK (wo_type IN ('PM', 'CM', 'BREAKDOWN', 'CALIBRATION', 'WARRANTY')),
    priority        text NOT NULL DEFAULT 'MEDIUM' CHECK (priority IN ('LOW', 'MEDIUM', 'HIGH', 'EMERGENCY')),
    description     text NOT NULL,
    failure_code    text,
    cause_code      text,
    remedy_code     text,
    failure_on      date,
    opened_on       date NOT NULL,
    planned_start   date,
    planned_end     date,
    closed_on       date,
    status          text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'SCHEDULED', 'IN_PROGRESS', 'COMPLETED', 'CLOSED', 'CANCELLED')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    CHECK (closed_on IS NULL OR closed_on >= opened_on),
    CHECK (planned_end IS NULL OR planned_start IS NULL OR planned_end >= planned_start)
);

CREATE TABLE eam.completions (
    id                  text PRIMARY KEY,
    completion_no       text NOT NULL UNIQUE,
    work_order_id       text NOT NULL REFERENCES eam.work_orders(id),
    completed_on        date NOT NULL,
    summary             text NOT NULL,
    meter_reading       numeric(16,2),
    verification_notes  text,
    accepted_by         text NOT NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system'
);

CREATE TABLE eam.operating_windows (
    id              text PRIMARY KEY,
    asset_id        text NOT NULL REFERENCES eam.assets(id),
    start_at        timestamptz NOT NULL,
    end_at          timestamptz NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    CHECK (end_at > start_at)
);

CREATE TABLE eam.downtime_events (
    id                  text PRIMARY KEY,
    asset_id            text NOT NULL REFERENCES eam.assets(id),
    work_order_id       text REFERENCES eam.work_orders(id),
    start_at            timestamptz NOT NULL,
    end_at              timestamptz NOT NULL,
    downtime_category   text NOT NULL CHECK (downtime_category IN ('PLANNED_PM', 'UNPLANNED_BREAKDOWN', 'CHANGEOVER', 'MATERIAL_SHORTAGE', 'UTILITY')),
    reason_code         text,
    reason              text NOT NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    CHECK (end_at > start_at)
);

-- ============================================================================
-- erp: Purchase Requisitions (PR) & Purchase Orders (PO)
-- ============================================================================

CREATE TABLE erp.purchase_requisitions (
    id              text PRIMARY KEY,
    pr_no           text NOT NULL UNIQUE,
    plant_id        text NOT NULL REFERENCES mdm.plants(id),
    cost_center_id  text REFERENCES mdm.cost_centers(id),
    source_type     text NOT NULL CHECK (source_type IN ('MRP', 'WORK_ORDER', 'MANUAL_MRO', 'SERVICE')),
    requested_by    text NOT NULL,
    requested_on    date NOT NULL,
    approved_by     text,
    approved_on     date,
    status          text NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT', 'SUBMITTED', 'APPROVED', 'PART_ORDERED', 'ORDERED', 'CANCELLED')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    CHECK (approved_on IS NULL OR approved_on >= requested_on)
);

CREATE TABLE erp.pr_lines (
    id                    text PRIMARY KEY,
    pr_id                 text NOT NULL REFERENCES erp.purchase_requisitions(id),
    line_no               integer NOT NULL CHECK (line_no > 0),
    item_id               text NOT NULL REFERENCES mdm.items(id),
    quantity              numeric(20,4) NOT NULL CHECK (quantity > 0),
    uom                   text NOT NULL CHECK (uom IN ('EA', 'KG', 'L', 'M', 'SET', 'HOUR', 'JOB')),
    needed_by_date        date NOT NULL,
    estimated_unit_price  numeric(20,4) CHECK (estimated_unit_price IS NULL OR estimated_unit_price >= 0),
    mrp_requirement_id    text REFERENCES pp.mrp_requirements(id),
    work_order_id         text REFERENCES eam.work_orders(id),
    sow_line_id           text REFERENCES clm.sow_lines(id),
    suggested_supplier_id text REFERENCES erp.suppliers(id),
    status                text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'PART_ORDERED', 'ORDERED', 'CANCELLED')),
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    created_by            text NOT NULL DEFAULT 'system',
    updated_by            text NOT NULL DEFAULT 'system',
    UNIQUE (pr_id, line_no)
);

CREATE TABLE erp.purchase_orders (
    id                text PRIMARY KEY,
    po_no             text NOT NULL UNIQUE,
    company_id        text NOT NULL REFERENCES mdm.companies(id),
    supplier_id       text NOT NULL REFERENCES erp.suppliers(id),
    supplier_site_id  text REFERENCES erp.supplier_sites(id),
    plant_id          text NOT NULL REFERENCES mdm.plants(id),
    cited_version_id  text REFERENCES clm.contract_versions(id),
    po_type           text NOT NULL DEFAULT 'STANDARD' CHECK (po_type IN ('STANDARD', 'SERVICE', 'BLANKET', 'SCHEDULING_AGREEMENT')),
    ordered_on        date NOT NULL,
    currency          text NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    payment_terms     text NOT NULL DEFAULT 'NET30',
    incoterms         text,
    buyer_id          text,
    approved_by       text,
    approved_on       date,
    status            text NOT NULL CHECK (status IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'PART_RECEIVED', 'CLOSED', 'CANCELLED')),
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    created_by        text NOT NULL DEFAULT 'system',
    updated_by        text NOT NULL DEFAULT 'system',
    CHECK (approved_on IS NULL OR approved_on >= ordered_on)
);

CREATE TABLE erp.po_lines (
    id                      text PRIMARY KEY,
    po_id                   text NOT NULL REFERENCES erp.purchase_orders(id),
    line_no                 integer NOT NULL CHECK (line_no > 0),
    item_id                 text NOT NULL REFERENCES mdm.items(id),
    part_sourcing_map_id    text REFERENCES pp.part_sourcing_map(id), -- Links PO line to authoritative PP sourcing mapping
    supplier_mpn            text, -- Snapshot of Supplier MPN at order time
    pr_line_id              text REFERENCES erp.pr_lines(id),
    sow_line_id             text REFERENCES clm.sow_lines(id),
    cost_center_id          text REFERENCES mdm.cost_centers(id),
    ship_to_location_id     text REFERENCES mdm.storage_locations(id),
    tax_code_id             text REFERENCES mdm.tax_codes(id),
    quantity                numeric(20,4) NOT NULL CHECK (quantity > 0),
    uom                     text NOT NULL CHECK (uom IN ('EA', 'KG', 'L', 'M', 'SET', 'HOUR', 'JOB')),
    unit_price              numeric(20,4) NOT NULL CHECK (unit_price >= 0),
    over_delivery_tol_pct   numeric(5,2) NOT NULL DEFAULT 0 CHECK (over_delivery_tol_pct >= 0),
    under_delivery_tol_pct  numeric(5,2) NOT NULL DEFAULT 0 CHECK (under_delivery_tol_pct >= 0),
    due_on                  date NOT NULL,
    status                  text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'PART_RECEIVED', 'RECEIVED', 'CLOSED', 'CANCELLED')),
    created_at              timestamptz NOT NULL DEFAULT now(),
    updated_at              timestamptz NOT NULL DEFAULT now(),
    created_by              text NOT NULL DEFAULT 'system',
    updated_by              text NOT NULL DEFAULT 'system',
    UNIQUE (po_id, line_no)
);

-- Link asset back to its acquisition PO line for warranty scenarios
ALTER TABLE eam.assets
    ADD COLUMN acquisition_po_line_id text REFERENCES erp.po_lines(id);

-- ============================================================================
-- wfm: Contractor Workforce Management (4 tables)
-- ============================================================================

CREATE TABLE wfm.resources (
    id                    text PRIMARY KEY,
    badge_no              text NOT NULL UNIQUE,
    supplier_id           text NOT NULL REFERENCES erp.suppliers(id),
    name                  text NOT NULL,
    role                  text NOT NULL,
    trade_skill           text,
    certification_status  text NOT NULL DEFAULT 'VALID' CHECK (certification_status IN ('VALID', 'EXPIRED', 'PENDING')),
    shift_pattern         text,
    active                boolean NOT NULL DEFAULT true,
    created_at            timestamptz NOT NULL DEFAULT now(),
    updated_at            timestamptz NOT NULL DEFAULT now(),
    created_by            text NOT NULL DEFAULT 'system',
    updated_by            text NOT NULL DEFAULT 'system'
);

CREATE TABLE wfm.assignments (
    id              text PRIMARY KEY,
    resource_id     text NOT NULL REFERENCES wfm.resources(id),
    work_order_id   text NOT NULL REFERENCES eam.work_orders(id),
    po_line_id      text REFERENCES erp.po_lines(id),
    sow_line_id     text REFERENCES clm.sow_lines(id),
    shift_code      text,
    planned_hours   numeric(8,2) CHECK (planned_hours IS NULL OR planned_hours > 0),
    starts_on       date NOT NULL,
    ends_on         date NOT NULL,
    status          text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    CHECK (ends_on >= starts_on)
);

CREATE TABLE wfm.time_entries (
    id              text PRIMARY KEY,
    assignment_id   text NOT NULL REFERENCES wfm.assignments(id),
    work_on         date NOT NULL,
    clock_in_at     timestamptz,
    clock_out_at    timestamptz,
    break_minutes   integer NOT NULL DEFAULT 0 CHECK (break_minutes >= 0),
    hours           numeric(8,2) NOT NULL CHECK (hours > 0 AND hours <= 24),
    time_type       text NOT NULL DEFAULT 'REGULAR' CHECK (time_type IN ('REGULAR', 'OVERTIME', 'HOLIDAY', 'NIGHT_SHIFT')),
    work_kind       text NOT NULL CHECK (work_kind IN ('ONSITE', 'SUBSTITUTE', 'OFFSITE')),
    capture_source  text NOT NULL DEFAULT 'BIOMETRIC_GATE' CHECK (capture_source IN ('BIOMETRIC_GATE', 'BADGE', 'MANUAL')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system',
    CHECK (clock_out_at IS NULL OR clock_in_at IS NULL OR clock_out_at > clock_in_at),
    UNIQUE (assignment_id, work_on, work_kind, time_type)
);

CREATE TABLE wfm.time_approvals (
    id              text PRIMARY KEY,
    time_entry_id   text NOT NULL UNIQUE REFERENCES wfm.time_entries(id),
    approved_hours  numeric(8,2) NOT NULL CHECK (approved_hours >= 0 AND approved_hours <= 24),
    status          text NOT NULL DEFAULT 'APPROVED' CHECK (status IN ('APPROVED', 'PARTIAL', 'REJECTED')),
    approved_on     date NOT NULL,
    approved_by     text NOT NULL,
    reason          text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    created_by      text NOT NULL DEFAULT 'system',
    updated_by      text NOT NULL DEFAULT 'system'
);

CREATE INDEX wo_asset_idx ON eam.work_orders (asset_id);
CREATE INDEX wo_sow_idx ON eam.work_orders (sow_id);
CREATE INDEX pr_lines_mrp_idx ON erp.pr_lines (mrp_requirement_id);
CREATE INDEX pr_lines_wo_idx ON erp.pr_lines (work_order_id);
CREATE INDEX po_supplier_idx ON erp.purchase_orders (supplier_id);
CREATE INDEX po_lines_po_idx ON erp.po_lines (po_id);
CREATE INDEX po_lines_pr_idx ON erp.po_lines (pr_line_id);
CREATE INDEX po_lines_sow_idx ON erp.po_lines (sow_line_id);
CREATE INDEX time_entries_assignment_idx ON wfm.time_entries (assignment_id);
