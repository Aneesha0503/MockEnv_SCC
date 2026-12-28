-- Stage 01 applies through this migration; Stage 02 adds usage of replacement/email tables.
CREATE TABLE erp.purchase_orders (
 id text PRIMARY KEY, supplier_id text NOT NULL REFERENCES erp.suppliers(id), plant_id text NOT NULL REFERENCES reference.plants(id),
 cited_version_id text NOT NULL REFERENCES clm.contract_versions(id),
 ordered_on date NOT NULL, currency text NOT NULL CHECK(currency='INR'),
 status text NOT NULL CHECK(status IN ('APPROVED','CLOSED','CANCELLED')),
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE erp.po_lines (
 id text PRIMARY KEY, po_id text NOT NULL REFERENCES erp.purchase_orders(id), line_no integer NOT NULL CHECK(line_no>0),
 item_id text NOT NULL REFERENCES reference.items(id), quantity numeric(20,4) NOT NULL CHECK(quantity>0),
 uom text NOT NULL CHECK(uom IN ('EA','KG','HOUR','JOB')), unit_price numeric(20,4) NOT NULL CHECK(unit_price>=0),
 due_on date NOT NULL, updated_at timestamptz NOT NULL DEFAULT now(), UNIQUE(po_id,line_no)
);
-- One physical receipt per line/event in this compact mock; multiple receipts may reference same line.
CREATE TABLE erp.receipts (
 id text PRIMARY KEY, po_line_id text NOT NULL REFERENCES erp.po_lines(id), received_on date NOT NULL,
 quantity numeric(20,4) NOT NULL CHECK(quantity>0), updated_at timestamptz NOT NULL DEFAULT now()
);
-- One authorized lot disposition per receipt in MVP; sample_count optional, not accepted quantity.
CREATE TABLE qms.inspections (
 id text PRIMARY KEY, receipt_id text NOT NULL UNIQUE REFERENCES erp.receipts(id),
 inspected_on date NOT NULL, inspected_quantity numeric(20,4) NOT NULL CHECK(inspected_quantity>0),
 accepted_quantity numeric(20,4) NOT NULL CHECK(accepted_quantity>=0),
 rejected_quantity numeric(20,4) NOT NULL CHECK(rejected_quantity>=0),
 sample_quantity numeric(20,4) CHECK(sample_quantity>0 AND sample_quantity<=inspected_quantity),
 reason text NOT NULL, approved_by text NOT NULL, updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK(accepted_quantity+rejected_quantity=inspected_quantity)
);
CREATE TABLE qms.replacement_requests (
 id text PRIMARY KEY, inspection_id text NOT NULL UNIQUE REFERENCES qms.inspections(id),
 notice_on date NOT NULL, due_on date NOT NULL, requested_quantity numeric(20,4) NOT NULL CHECK(requested_quantity>0),
 updated_at timestamptz NOT NULL DEFAULT now(), CHECK(due_on>=notice_on)
);
CREATE TABLE qms.replacement_receipts (
 request_id text NOT NULL REFERENCES qms.replacement_requests(id),
 receipt_id text PRIMARY KEY REFERENCES erp.receipts(id), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE erp.invoices (
 id text PRIMARY KEY, po_id text NOT NULL REFERENCES erp.purchase_orders(id), invoice_no text NOT NULL UNIQUE,
 invoice_on date NOT NULL, received_on date NOT NULL, currency text NOT NULL CHECK(currency='INR'),
 status text NOT NULL CHECK(status IN ('RECEIVED','APPROVED','HELD','PART_PAID','PAID')),
 total numeric(20,2) NOT NULL CHECK(total>=0), submission_channel text NOT NULL CHECK(submission_channel IN ('EMAIL','PORTAL')),
 updated_at timestamptz NOT NULL DEFAULT now(), CHECK(received_on>=invoice_on)
);
CREATE TABLE erp.invoice_lines (
 id text PRIMARY KEY, invoice_id text NOT NULL REFERENCES erp.invoices(id), line_no integer NOT NULL CHECK(line_no>0),
 po_line_id text NOT NULL REFERENCES erp.po_lines(id), quantity numeric(20,4) NOT NULL CHECK(quantity>0),
 unit_price numeric(20,4) NOT NULL CHECK(unit_price>=0), line_total numeric(20,2) NOT NULL CHECK(line_total>=0),
 updated_at timestamptz NOT NULL DEFAULT now(), UNIQUE(invoice_id,line_no),
 CHECK(line_total=round(quantity*unit_price,2))
);
CREATE TABLE erp.invoice_holds (
 id text PRIMARY KEY, invoice_id text NOT NULL REFERENCES erp.invoices(id),
 amount numeric(20,2) NOT NULL CHECK(amount>0), reason text NOT NULL,
 placed_on date NOT NULL, released_on date, updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK(released_on IS NULL OR released_on>=placed_on)
);
CREATE TABLE erp.payments (
 id text PRIMARY KEY, supplier_id text NOT NULL REFERENCES erp.suppliers(id), paid_on date NOT NULL,
 currency text NOT NULL CHECK(currency='INR'), amount numeric(20,2) NOT NULL CHECK(amount>0),
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE erp.payment_applications (
 id text PRIMARY KEY, payment_id text NOT NULL REFERENCES erp.payments(id), invoice_id text NOT NULL REFERENCES erp.invoices(id),
 applied_on date NOT NULL, amount numeric(20,2) NOT NULL CHECK(amount>0), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE dms.emails (
 id text PRIMARY KEY, document_id text NOT NULL UNIQUE REFERENCES dms.documents(id),
 sender text NOT NULL, recipient text NOT NULL, subject text NOT NULL,
 sent_at timestamptz NOT NULL, source_event_id text REFERENCES control.events(id),
 updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE dms.email_attachments (
 email_id text NOT NULL REFERENCES dms.emails(id), document_id text NOT NULL REFERENCES dms.documents(id),
 updated_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(email_id,document_id)
);
CREATE INDEX po_supplier ON erp.purchase_orders(supplier_id);
CREATE INDEX po_lines_parent ON erp.po_lines(po_id);
CREATE INDEX receipts_line ON erp.receipts(po_line_id);
CREATE INDEX invoices_po ON erp.invoices(po_id);
CREATE INDEX invoice_line_parent ON erp.invoice_lines(invoice_id);
CREATE INDEX invoice_line_po ON erp.invoice_lines(po_line_id);
CREATE INDEX payment_invoice ON erp.payment_applications(invoice_id);
