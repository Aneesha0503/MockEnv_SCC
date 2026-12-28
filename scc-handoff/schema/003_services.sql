-- Stage 03 only
CREATE TABLE eam.assets (
 id text PRIMARY KEY, plant_id text NOT NULL REFERENCES reference.plants(id), name text NOT NULL,
 commissioned_on date NOT NULL, updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE eam.work_orders (
 id text PRIMARY KEY, asset_id text NOT NULL REFERENCES eam.assets(id), po_line_id text NOT NULL REFERENCES erp.po_lines(id),
 opened_on date NOT NULL, closed_on date, description text NOT NULL, updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK(closed_on IS NULL OR closed_on>=opened_on)
);
CREATE TABLE eam.completions (
 id text PRIMARY KEY, work_order_id text NOT NULL REFERENCES eam.work_orders(id), completed_on date NOT NULL,
 summary text NOT NULL, accepted_by text NOT NULL, updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE wfm.resources (
 id text PRIMARY KEY, supplier_id text NOT NULL REFERENCES erp.suppliers(id), name text NOT NULL, role text NOT NULL,
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE wfm.assignments (
 id text PRIMARY KEY, resource_id text NOT NULL REFERENCES wfm.resources(id), work_order_id text NOT NULL REFERENCES eam.work_orders(id),
 starts_on date NOT NULL, ends_on date NOT NULL, updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK(ends_on>=starts_on)
);
-- One resource-day entry; allow separately identified approved substitute/offsite entries.
CREATE TABLE wfm.time_entries (
 id text PRIMARY KEY, assignment_id text NOT NULL REFERENCES wfm.assignments(id),
 work_on date NOT NULL, hours numeric(8,2) NOT NULL CHECK(hours>0 AND hours<=24),
 work_kind text NOT NULL CHECK(work_kind IN ('ONSITE','SUBSTITUTE','OFFSITE')),
 updated_at timestamptz NOT NULL DEFAULT now(), UNIQUE(assignment_id,work_on,work_kind)
);
CREATE TABLE wfm.time_approvals (
 id text PRIMARY KEY, time_entry_id text NOT NULL UNIQUE REFERENCES wfm.time_entries(id),
 approved_hours numeric(8,2) NOT NULL CHECK(approved_hours>=0 AND approved_hours<=24),
 approved_on date NOT NULL, approved_by text NOT NULL, reason text NOT NULL,
 updated_at timestamptz NOT NULL DEFAULT now()
);
-- ERP acceptance is independent from WFM evidence and can exceed it intentionally.
CREATE TABLE erp.service_entries (
 id text PRIMARY KEY, po_line_id text NOT NULL REFERENCES erp.po_lines(id),
 completion_id text NOT NULL REFERENCES eam.completions(id), accepted_hours numeric(12,2) NOT NULL CHECK(accepted_hours>0),
 accepted_on date NOT NULL, approved_by text NOT NULL, updated_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE erp.invoice_lines ADD COLUMN service_entry_id text REFERENCES erp.service_entries(id);
CREATE INDEX time_assignment ON wfm.time_entries(assignment_id);
CREATE INDEX service_po ON erp.service_entries(po_line_id);
