-- Stage 06 optional stories: availability and warranty evidence. No production claims.
CREATE TABLE eam.operating_windows (
 id text PRIMARY KEY, asset_id text NOT NULL REFERENCES eam.assets(id),
 start_at timestamptz NOT NULL, end_at timestamptz NOT NULL,
 updated_at timestamptz NOT NULL DEFAULT now(), CHECK(end_at>start_at)
);
CREATE TABLE eam.downtime_events (
 id text PRIMARY KEY, asset_id text NOT NULL REFERENCES eam.assets(id),
 start_at timestamptz NOT NULL, end_at timestamptz NOT NULL, reason text NOT NULL,
 updated_at timestamptz NOT NULL DEFAULT now(), CHECK(end_at>start_at)
);
ALTER TABLE eam.assets ADD COLUMN acquisition_po_line_id text REFERENCES erp.po_lines(id);
ALTER TABLE eam.work_orders ADD COLUMN failure_on date;
ALTER TABLE erp.claims ADD COLUMN work_order_id text REFERENCES eam.work_orders(id);
