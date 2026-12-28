# Schema v2 Draft DDL (`scc-handoff/schema_v2/`)

Draft PostgreSQL 15+ DDL for review. **Does not modify the active v1 schema (`scc-handoff/schema/`), Alembic migrations, or running backend.**

## Application Order (Fresh PostgreSQL Database)
1. `001_reference_and_control.sql` — 9 schemas, `mdm` (8 tables incl. `product_variants`, `plants.plant_gln`, `items.oem_number`), `control` (7 tables; `contract_facts` added in file 2)
2. `002_clm.sql` — `erp` supplier master/sites/scorecards/AVL (4, incl. `supplier_mpn` & site `gln`), `clm` contracts/versions/lines/SOW/SOW lines/history (6), `control.contract_facts` (1)
3. `003_pp.sql` — `pp` Production Planning (7): `production_plans`, `bom_headers`, `bom_lines` (`MAKE`|`BUY`), `mrp_runs`, `mrp_requirements`, `production_orders`, `part_sourcing_map`
4. `004_procurement_and_maintenance.sql` — `eam` (6), `erp` PR/PO (4, incl. `po_lines.part_sourcing_map_id` FK), `wfm` (4)
5. `005_receiving_quality_and_ap.sql` — `erp` GRN (2), `qms` (5), `erp` SES (2), `erp` AP (5)
6. `006_recovery_and_dms.sql` — `erp` recovery (5), `dms` (4)

Total: **70 tables across 9 schemas** (62 business tables + 8 `control` tables).

## Key Cross-Table Invariants to Verify (Beyond SQL `CHECK`)
- `pp.bom_lines.procurement_type` matches `mdm.items.procurement_type` (`MAKE` or `BUY` only; no subcontracting).
- `pp.mrp_requirements` with `action_type = 'PRODUCTION_ORDER'` link to `MAKE` items; `'PURCHASE_REQ'` link to `BUY` items.
- `erp.approved_suppliers.quota_pct` sums to `100.00` across active `APPROVED` suppliers for the same `(plant_id, item_id)` window (when quota splitting is used).
- `erp.po_lines` referencing `erp.pr_lines` match item/UOM compatibility; `po_lines.sow_line_id` matches `SERVICE` items and parent `clm.statements_of_work.supplier_id`.
- `erp.goods_receipt_lines` accept `GOODS` items only; reversal GRNs (`movement_type = '102'`) reference an earlier posted GRN line.
- `erp.invoice_lines` support line-level 3-way match (`po_line_id` + `receipt_line_id` for goods, or `service_entry_line_id` for services). Multi-PO invoices leave `invoices.po_id` nullable.
- Sum of `payment_applications.amount` + `credit_applications.amount` ≤ `invoices.total`; payment net amount = gross − TDS withheld.
- No business table holds a foreign key into `control.*`.
