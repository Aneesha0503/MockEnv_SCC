-- Kaveri Auto Works — Schema v2 (Draft DDL for Review)
-- File 3/6: pp (Production Planning) — 6 tables.
-- Flow: MPS (production_plans) -> BOM (MAKE/BUY) -> MRP -> Production Order (MAKE) or PR (BUY).
-- Explicitly NO subcontracting / job-work.

CREATE TABLE pp.production_plans (
    id                text PRIMARY KEY,
    plan_no           text NOT NULL UNIQUE,
    plant_id          text NOT NULL REFERENCES mdm.plants(id),
    finished_item_id  text NOT NULL REFERENCES mdm.items(id),
    planned_qty       numeric(20,4) NOT NULL CHECK (planned_qty > 0),
    uom               text NOT NULL CHECK (uom IN ('EA', 'KG', 'L', 'M', 'SET')),
    period_from       date NOT NULL,
    period_to         date NOT NULL,
    status            text NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT', 'RELEASED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')),
    approved_by       text,
    approved_at       timestamptz,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    created_by        text NOT NULL DEFAULT 'system',
    updated_by        text NOT NULL DEFAULT 'system',
    CHECK (period_to >= period_from)
);

CREATE TABLE pp.bom_headers (
    id                text PRIMARY KEY,
    bom_no            text NOT NULL UNIQUE,
    plant_id          text NOT NULL REFERENCES mdm.plants(id),
    parent_item_id    text NOT NULL REFERENCES mdm.items(id),
    variant_id        text REFERENCES mdm.product_variants(id), -- NULL = applies to all variants of parent_item
    revision          text NOT NULL DEFAULT 'A',
    base_qty          numeric(20,4) NOT NULL DEFAULT 1 CHECK (base_qty > 0),
    uom               text NOT NULL CHECK (uom IN ('EA', 'KG', 'L', 'M', 'SET')),
    effective_from    date NOT NULL,
    effective_to      date,
    status            text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('DRAFT', 'ACTIVE', 'SUPERSEDED')),
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    created_by        text NOT NULL DEFAULT 'system',
    updated_by        text NOT NULL DEFAULT 'system',
    CHECK (effective_to IS NULL OR effective_to > effective_from),
    UNIQUE (plant_id, parent_item_id, revision)
);

CREATE TABLE pp.bom_lines (
    id                text PRIMARY KEY,
    bom_id            text NOT NULL REFERENCES pp.bom_headers(id),
    line_no           integer NOT NULL CHECK (line_no > 0),
    child_item_id     text NOT NULL REFERENCES mdm.items(id),
    qty_per_base      numeric(20,4) NOT NULL CHECK (qty_per_base > 0),
    uom               text NOT NULL CHECK (uom IN ('EA', 'KG', 'L', 'M', 'SET')),
    scrap_pct         numeric(6,3) NOT NULL DEFAULT 0 CHECK (scrap_pct >= 0 AND scrap_pct < 100),
    procurement_type  text NOT NULL CHECK (procurement_type IN ('MAKE', 'BUY')),
    issue_location_id text REFERENCES mdm.storage_locations(id),
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    created_by        text NOT NULL DEFAULT 'system',
    updated_by        text NOT NULL DEFAULT 'system',
    UNIQUE (bom_id, line_no)
);

CREATE TABLE pp.mrp_runs (
    id                text PRIMARY KEY,
    run_no            text NOT NULL UNIQUE,
    plant_id          text NOT NULL REFERENCES mdm.plants(id),
    run_on            timestamptz NOT NULL,
    horizon_from      date NOT NULL,
    horizon_to        date NOT NULL,
    status            text NOT NULL DEFAULT 'COMPLETED' CHECK (status IN ('RUNNING', 'COMPLETED', 'SUPERSEDED', 'FAILED')),
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    created_by        text NOT NULL DEFAULT 'system',
    updated_by        text NOT NULL DEFAULT 'system',
    CHECK (horizon_to >= horizon_from)
);

CREATE TABLE pp.mrp_requirements (
    id                  text PRIMARY KEY,
    mrp_run_id          text NOT NULL REFERENCES pp.mrp_runs(id),
    production_plan_id  text REFERENCES pp.production_plans(id),
    item_id             text NOT NULL REFERENCES mdm.items(id),
    needed_by_date      date NOT NULL,
    gross_qty           numeric(20,4) NOT NULL CHECK (gross_qty >= 0),
    on_hand_qty         numeric(20,4) NOT NULL DEFAULT 0 CHECK (on_hand_qty >= 0),
    open_po_qty         numeric(20,4) NOT NULL DEFAULT 0 CHECK (open_po_qty >= 0),
    net_qty             numeric(20,4) NOT NULL CHECK (net_qty >= 0),
    uom                 text NOT NULL CHECK (uom IN ('EA', 'KG', 'L', 'M', 'SET')),
    action_type         text NOT NULL CHECK (action_type IN ('PRODUCTION_ORDER', 'PURCHASE_REQ', 'NONE')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system'
);

-- Lightweight in-house shop-floor build order for MAKE items only.
CREATE TABLE pp.production_orders (
    id                  text PRIMARY KEY,
    prod_order_no       text NOT NULL UNIQUE,
    plant_id            text NOT NULL REFERENCES mdm.plants(id),
    item_id             text NOT NULL REFERENCES mdm.items(id),
    mrp_requirement_id  text REFERENCES pp.mrp_requirements(id),
    planned_qty         numeric(20,4) NOT NULL CHECK (planned_qty > 0),
    completed_qty       numeric(20,4) NOT NULL DEFAULT 0 CHECK (completed_qty >= 0),
    uom                 text NOT NULL CHECK (uom IN ('EA', 'KG', 'L', 'M', 'SET')),
    planned_start       date NOT NULL,
    planned_end         date NOT NULL,
    actual_start        date,
    actual_end          date,
    status              text NOT NULL DEFAULT 'PLANNED' CHECK (status IN ('PLANNED', 'RELEASED', 'IN_PROGRESS', 'COMPLETED', 'CLOSED', 'CANCELLED')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    created_by          text NOT NULL DEFAULT 'system',
    updated_by          text NOT NULL DEFAULT 'system',
    CHECK (planned_end >= planned_start),
    CHECK (actual_end IS NULL OR actual_start IS NULL OR actual_end >= actual_start)
);

CREATE INDEX pp_plans_plant_idx ON pp.production_plans (plant_id, period_from);
CREATE INDEX pp_bom_parent_idx ON pp.bom_headers (parent_item_id);
CREATE INDEX pp_bom_lines_child_idx ON pp.bom_lines (child_item_id);
CREATE INDEX pp_mrp_req_plan_idx ON pp.mrp_requirements (production_plan_id);
CREATE INDEX pp_mrp_req_item_idx ON pp.mrp_requirements (item_id, needed_by_date);
CREATE INDEX pp_prod_orders_mrp_idx ON pp.production_orders (mrp_requirement_id);

-- Authoritative Production Planning mapping table linking:
-- Component | OEM Number | Supplier | Supplier MPN | Plant/GLN | Model/Variant
-- Referenced by erp.po_lines.part_sourcing_map_id for POs created from this mapping.
CREATE TABLE pp.part_sourcing_map (
    id                text PRIMARY KEY,
    mapping_code      text NOT NULL UNIQUE, -- e.g. PSM-0001
    item_id           text NOT NULL REFERENCES mdm.items(id),
    oem_number        text NOT NULL,        -- matches mdm.items.oem_number (e.g. 7A12345)
    component         text NOT NULL,        -- e.g. Front bumper
    supplier_id       text NOT NULL REFERENCES erp.suppliers(id),
    supplier_mpn      text NOT NULL,        -- e.g. BP-778
    plant_id          text NOT NULL REFERENCES mdm.plants(id),
    plant_gln         text,                 -- matches mdm.plants.plant_gln (e.g. GLN-00123)
    variant_id        text REFERENCES mdm.product_variants(id), -- NULL = All variants
    model_variant     text NOT NULL,        -- e.g. Model X - Base / Model X - All variants
    effective_from    date NOT NULL,
    effective_to      date,
    active            boolean NOT NULL DEFAULT true,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    created_by        text NOT NULL DEFAULT 'system',
    updated_by        text NOT NULL DEFAULT 'system',
    CHECK (effective_to IS NULL OR effective_to > effective_from)
);

CREATE INDEX pp_psm_item_idx ON pp.part_sourcing_map (item_id);
CREATE INDEX pp_psm_supplier_idx ON pp.part_sourcing_map (supplier_id);
CREATE INDEX pp_psm_plant_idx ON pp.part_sourcing_map (plant_id);
CREATE INDEX pp_psm_variant_idx ON pp.part_sourcing_map (variant_id);
CREATE INDEX pp_psm_oem_idx ON pp.part_sourcing_map (oem_number);

