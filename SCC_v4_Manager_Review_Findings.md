# SCC v4 Mock Manufacturing Enterprise Environment — Complete Manager Audit Findings

- **Audit Date:** 2026-12-29
- **Reviewer Persona:** Veteran Automotive Manufacturing Manager (independent, product-level review — zero sugarcoating)
- **Audit Mode:** Strictly read-only inspection of live database (`scc_v4_mock`), running backend APIs (`/openapi.json`, live HTTP probes), container storage, generated documents (`storage/doc_maker/`), presets/config wiring, and `README.md`
- **Active Environment Inspected:**
  - Backend: `mockenv-backend-1` (`http://127.0.0.1:8080`)
  - Frontend: `mockenv-frontend-1` (`http://127.0.0.1:5173`)
  - Database: `mockenv-db-1` (`127.0.0.1:5433`, PostgreSQL, DB `scc_v4_mock`, current size **`23 MB`**)
  - Profile: `dev_balanced` (`Apex Global Automotive Corp.`, tenant `global-auto-ref`, 13 source schemas, 149 tables)
- **Final Sign-Off Decision:** **REJECT — DO NOT RELEASE**

---

## 1. Executive Summary

The repository has a **strong architectural blueprint** (13 cleanly separated source schemas, spotless basic accounting/GRN math, realistic entity naming, and strong legacy contract templates like `G-MSA.pdf`).

However, as a **finished mock enterprise product**, it fails sign-off across nearly every operational dimension:
1. **Hollow operational data ("Potemkin Village"):** Exactly **1 token row** per table in `maintenance`, `quality`, `trade`, and `communication` (plus 13 total rows across 9 `risk` tables).
2. **Disconnected configuration:** Key config parameters in `dev_balanced.json` are **never read** by `backend/app/v4/generator/`. Fixing config values will not fix the data.
3. **Missing v4 documents (`404`):** All **121** `.docx` files referenced in `document.document_assets` do not exist on disk and return **`HTTP 404`** on download.
4. **Security & isolation failures:** RLS is **bypassed** because runtime role `scc_mock` has `rolsuper = t` and `rolbypassrls = t`; API endpoints respond **`200 OK`** with **zero authentication**; scenario IDs leak directly into source records.
5. **Broken event/trigger engine:** Only **6 hardcoded one-shot buttons** keyed globally on `event_key`, stamping real host wall-clock time (`2026-12-29`) instead of the synthetic business clock (`2026-06-30`), and duplicating identical file hashes on DMS document replacement.
6. **Documentation honesty gaps:** `README.md` advertises features that are broken, bypassed, or unimplemented in the live runtime.

---

## 2. Database Schema & Row-Count Reality (13 Schemas · 149 Tables)

| Schema | Total Tables | Empty Tables | Total Rows | Manager Assessment |
|---|---:|---:|---:|---|
| `commercial` | 10 | 0 | 776 | Decent catalog descriptions; weak `uom_conversions` (1 row) and flat rebate thresholds |
| `communication` | 7 | 0 | **7** | 1 row per table; `communication_messages.body_ref` is **blank** |
| `contract` | 23 | 0 | 7,070 | Heavily over-indexed on paper contracts; 73% have no POs |
| `document` | 9 | **5** | 882 | 5 tables completely empty; `.docx` files missing on disk (`404`) |
| `finance` | 14 | 0 | 220 | 1 credit entitlement (`$83`); fake duplicate FX feeds on 1 single date |
| `maintenance` | 9 | 0 | **9** | **1 asset, 1 PM plan, 1 work order, 1 acceptance, 1 downtime event** for 15 sites |
| `organisation` | 11 | 0 | 87 | All 15 `site_calendars` have `holidays = []` |
| `platform` | 12 | **3** | 19 | `legal_holds`, `retention_policies`, `service_accounts` are empty |
| `procurement` | 11 | 0 | 205 | Toy 1-to-1-to-1 pipeline (47 POs / 47 lines / 47 GRNs); 0 split deliveries |
| `quality` | 11 | 0 | **11** | **1 inspection, 1 NCR, 1 CAPA, 1 warranty claim, 1 replacement** |
| `risk` | 9 | 0 | **13** | 1 beneficial ownership link, 1 risk assessment, 1 risk exposure, 1 screening source |
| `supplier` | 15 | 0 | 792 | Flat hierarchy: 0 `parent_supplier_id`, 0 `suspended`, 0 revoked certs |
| `trade` | 8 | 0 | **8** | **1 HS classification, 1 tariff measure** (`MX→US` at 2.5%), 1 entry |

### Completely Empty Tables (8 Total)
- **`document` (5):** `document_access_policies`, `document_extraction_runs`, `document_processing_issues`, `document_sections`, `extracted_facts`
- **`platform` (3):** `legal_holds`, `retention_policies`, `service_accounts`

### 1-Row Token Operational Tables
Every single table in `maintenance` (9/9), `quality` (11/11), `trade` (8/8), and `communication` (7/7), plus most tables in `risk` (7/9), contains **exactly 1 row** — creating the appearance of populated domains without real operational volume.

---

## 3. Disconnected Configuration (Why Editing Config Won't Fix This)

The preset (`backend/app/v4/presets/dev_balanced.json`) already asks for realistic multinational automotive volumes and discrepancy ratios. **The generator ignores them.**

### Verified Unused Config Keys (Zero References in `backend/app/v4/generator/`)
| Config Key | Value in `dev_balanced.json` | Actual Live DB Output |
|---|---|---|
| `tariff_measure_count` | `20` | **1** row in `trade.tariff_measures` |
| `split_delivery_ratio` | `0.25` | **0** split deliveries (47 POs → 47 GRNs) |
| `work_orders_per_contract_per_month` | `[1, 2]` | **1** row in `maintenance.work_orders` |
| `document_formats` | `["PDF", "EML", "JSON"]` | **121 `.docx`**, 0 PDF, 0 EML, 0 JSON |
| `po_lines_per_po` | `[1, 3]` | **47 POs → 47 PO lines** (1 line on every PO) |

*(These keys exist only in `config_schema.json`, preset JSON files, and for two of them in `config.py` — never in `generator/`.)*

### Other Config-vs-DB Mismatches
| Config Expectation | Actual Live DB Output |
|---|---|
| `pos_per_contract_per_year: [1, 3]` (173 contracts) | Only **47** POs total (**73% of contracts have zero POs**) |
| `stale_price_invoice_ratio: 0.12` | **1 / 47** price mismatch |
| `overbilled_qty_invoice_ratio: 0.10` | **0 / 47** quantity mismatches |
| `short_delivery_ratio: 0.10` | Only **1** `partially_received` PO |
| `revoked_cert_ratio: 0.02` | **0** revoked certificates (`139` active, `11` expired) |
| `fx_rate_types: ["SPOT", "AVG_MONTHLY"]` | Only `SPOT` rates exist; **0** `AVG_MONTHLY` |
| `beneficial_ownership_depth: 2` | Only **1** row in `beneficial_ownership_links` (depth 1) |
| `origin_preference_programs: ["USMCA", "MFN", "SECTION_301"]` | Only 1 tariff row (`MX→US`, `0.025000`) |

---

## 4. Procurement, Fulfillment & Financial Realism Defects

1. **Toy 1-to-1-to-1 transactional pipeline:**
   - 47 POs → **47 PO lines** (zero multi-line POs)
   - 47 POs → **47 GRNs** (zero split deliveries, zero ASNs)
   - 47 GRNs → **47 Invoices** (zero consolidated or multi-PO invoices)
   - Discrepancies in those 47 lines: `1` rejected GRN line, `0` quarantined lines, `1` partial accept line, `1` price mismatch, `0` quantity mismatches.
2. **Services received on a warehouse dock (`goods_receipts`) instead of `service_entries`:**
   - `master_supply`: 37 POs → 37 GRNs
   - **`maintenance`: 5 POs → 5 GRNs** *(domain violation: preventive maintenance belongs in `service_entries`)*
   - **`logistics`: 5 POs → 5 GRNs** *(domain violation: freight/logistics belongs in `service_entries`)*
   - `procurement.service_entries` has only **1** row.
   - **4 of 7 contract families have zero POs:** `framework`, `msa_sow`, `it_saas`, `construction_capex`.
3. **Closed POs on non-active suppliers (no waiver/override):**
   - `PO-000017` — `Brampton Plastics S.A. de C.V.` (`onboarding`) → **`closed`**
   - `PO-000018` — `Cascadia Alloys GmbH` (`onboarding`) → **`closed`**
   - `PO-000030` — `Osprey Suspension Pvt. Ltd.` (`probation`) → **`received`**
4. **Blank `source_record_key` (broken ERP/EAM traceability):**
   - `contract.contracts`: **173 / 173 blank**
   - `procurement.purchase_orders`: **47 / 47 blank**
   - `procurement.goods_receipts`: **47 / 47 blank**
   - `finance.invoices`: **47 / 47 blank**
   - `maintenance.work_orders`: **1 / 1 blank**
   - *(Only `supplier.suppliers` populated it, e.g. `VEND-10000`.)*
5. **Pocket-change credit entitlement:**
   - Only **1** row in `finance.credit_entitlements`: `ENT-A01-001` for **`12,500.00 JPY` (~$83 USD)** — unrealistic for an enterprise automotive overdue-recovery escalation.
6. **Fake duplicate FX feeds on one single date:**
   - `finance.fx_rate_sets` has only **10 rows**, all for **`2026-03-15`** across a 2-year horizon (`2025-01-01` to `2026-12-31`).
   - Both "independent" providers (`ECB_REF` and `FED_H10`) published the **exact same 4 v1 rates** (`USD/EUR 0.920000`, `USD/MXN 17.450000`, `USD/JPY 151.250000`, `USD/INR 83.400000`).
7. **Unscaled rebate thresholds across currencies (`commercial.rebate_programs`):**
   - Every currency received the exact same hardcoded **`250,000.00`** threshold without FX conversion:
     - `EUR 250,000` ≈ $271,000 USD
     - `MXN 250,000` ≈ $14,300 USD
     - `INR 250,000` ≈ $3,000 USD
     - `JPY 250,000` ≈ **$1,650 USD** (2% annual volume rebate triggered after $1,650 of spend)
8. **US direct-material sales tax quirk:**
   - All **9 / 9** US POs charge flat **`6% SALES_TAX_MI`**. Direct production components in automotive manufacturing are typically sales-tax exempt under industrial processing / resale exemptions.
9. **Flat supplier hierarchy & sparse event history:**
   - 50 suppliers: **0** `parent_supplier_id` links, **0** `suspended` suppliers, **1** row in `supplier_relationships`.
   - 48 executed amendments, only **1** `AMENDMENT_EXECUTED` row in `contract.contract_events`.
10. **Expired-cert exposure (8 POs):**
    - 8 POs are linked to suppliers carrying at least one `expired` certification row (`supplier_certifications`).

---

## 5. Event Engine & Synthetic Clock Defects (`backend/app/v4/events.py`)

1. **6 hardcoded one-shot triggers (not a simulator):**
   - `EXECUTE_DRAFT_AMENDMENT`, `REPUBLISH_FX_RATE`, `EXPIRE_SUPPLIER_CERT`, `ADD_SANCTIONS_MATCH`, `REPLACE_CONTRACT_DOCUMENT`, `MARK_CREDIT_OVERDUE`.
   - Idempotency is keyed globally on `event_key` — each event can only execute **once ever**. You cannot expire a second supplier's cert or execute a second amendment.
2. **Synthetic clock is disconnected (pure theater):**
   - Advancing the clock only writes a `CLOCK_ADVANCED` row into `platform.audit_events`.
   - Events stamp real host wall-clock time (`datetime.now(timezone.utc)`):
     - `finance.credit_recovery_events` shows `requested: 2026-02-01`, `applied: 2026-03-20`, **`overdue: 2026-12-29 07:51:31`**!
     - `EXECUTE_DRAFT_AMENDMENT`, `REPUBLISH_FX_RATE`, `ADD_SANCTIONS_MATCH`, and `MARK_CREDIT_OVERDUE` all stamp `2026-12-29` while the synthetic business time is `2026-06-30`.
3. **Copy-paste DMS replacement fraud (`REPLACE_CONTRACT_DOCUMENT`):**
   - `CON-000001 Executed Agreement` (`v1`) and `CON-000001 Executed Agreement (DMS Replacement v3)` (`v3`) point to the **exact same `storage_ref`** (`v4/current_run/documents/CON-000001_v1.docx`) and the **exact same `sha256` prefix** (`47b93c1ddb0a6899`).
   - Total `document_assets`: **121** rows, **120** unique SHA-256 hashes.
4. **Missing shop-floor & commercial lifecycle triggers:**
   - Zero triggers for late delivery alerts, dock rejections/NCRs, uncompleted PM month-end billing, duplicate invoice arrival, mid-shipment tariff changes, PO change orders, or warranty replacement POs.

---

## 6. Deep Automotive Domain Gaps

1. **Empty holiday calendars (`organisation.site_calendars`):**
   - All **15** site calendars across `US`, `MX`, `DE`, `JP`, and `IN` have **`holidays = []`** and identical `working_days = {1,2,3,4,5}` (no plant shifts, no shutdowns). Scenario `X13` cannot be meaningfully tested.
2. **No Delegation of Authority (DoA) tiers (`contract.amendment_approvals`):**
   - All **75** rows share the exact same hardcoded `approval_stage = 'legal_and_commercial'` and `approver_scope = 'global_procurement'` (`46` approved, `24` pending, `5` rejected). No dollar limits or VP vs Plant Manager levels.
3. **No staggered PO release schedules (`procurement.purchase_order_schedules`):**
   - Only **3** rows across 47 POs — all `schedule_no = 1`, all due **`2026-03-15`**. Zero weekly/monthly blanket call-offs (`DELFOR`/`DELJIT`).
4. **Minimal UOM conversions (`commercial.uom_conversions`):**
   - Only **1** row (`MT → KG = 1000.000000`). No packaging, imperial-to-metric, or purchased-vs-consumed conversions exercised.
5. **Static PPAP statuses (`commercial.part_supplier_qualifications`):**
   - **10 / 10** rows are `ppap_approved`. Zero pending, interim, conditional, or expired PPAPs.
6. **Shallow beneficial ownership (`risk.beneficial_ownership_links`):**
   - Only **1** row (`62.50%`, `REG-BENEFICIAL-2026`), depth 1 — no depth-2 parent/grandparent chain or minority-vs-majority contrast.
7. **Low HS-code diversity (`commercial.goods_catalog_items`):**
   - 120 unique automotive part descriptions, only **16** unique `hs_code_default` values.

---

## 7. Document Quality Review

### A. Live v4 Documents (`document.document_assets` + `document.extracted_clauses`) — **FAIL**
1. **Missing files / `HTTP 404`:**
   - `/app/storage/v4/` **does not exist** inside `mockenv-backend-1` (only legacy `doc_maker`, `epoch_17`, `lifecycles`, `synth_data`).
   - `find / -name 'CON-000001_v1.docx'` returned empty.
   - Live download test `GET /api/v1/v4/documents/{first_id}/download` returned **`HTTP 404`**.
2. **Wrong formats:** All 121 rows have `.docx` media type; **0** PDFs, **0** EMLs, **0** JSONs.
3. **Cookie-cutter clauses:** 640 clauses across 80 docs use only **8** `clause_ref` templates:
   - `CL-FX-01`: 80 rows, **1** unique text
   - `CL-QLT-01`: 80 rows, **1** unique text
   - `CL-SVC-01`: 80 rows, **1** unique text *(stamped on every doc regardless of contract type)*
   - `CL-TRD-01`: 80 rows, **1** unique text *(stamped on every doc regardless of domestic/cross-border)*
   - `CL-WAR-01`: 80 rows, **3** unique texts
   - `CL-PRC-01`: 80 rows, **5** unique texts
   - `CL-PAY-01`: 80 rows, **21** unique texts
   - `CL-DEL-01`: 80 rows, **60** unique texts
4. **41 / 121 documents have zero extracted clauses.**
5. **Language mismatch:** `document_assets` labels **96 / 121** docs non-English (`de`: 28, `ja`: 28, `hi`: 22, `es`: 18, `en`: 25), yet sampled extracted clauses are **100% English**.
6. **Disconnected identity:** The only readable PDFs on disk (`storage/doc_maker/`) belong to the old **Kaveri Auto Works** world (`INR`, `BRG-A100`), not live v4 **Apex Global Automotive Corp.**

### B. Legacy `doc_maker` PDFs (Actually Readable on Disk)
- **`storage/doc_maker/PK-GOODS-KAW/G-MSA.pdf` — PASS:**
  - Clean layout, proper headers/footers, realistic automotive legal language (distinguishes dock receipt from quality acceptance, mandates batch traceability, written Deviation Approvals, formal ECNs, precedence rules, covered goods table).
  - *Minor nitpicks:* Both `Signature: __________` lines are blank despite status `Approved`; `PARENT / FRAMEWORK REFERENCE` is empty.
- **`storage/doc_maker/evidence/INV-2026-0720.pdf` — FAIL:**
  - **6 blank boxes:** `SUPPLIER / ISSUER`, `BILL TO`, `DELIVERY REFERENCE`, `PAYMENT TERMS`, `RECORD STATUS`, `RECORD TIMESTAMP`.
  - **Blank authorization block:** `Position`, `Date`, `Decision / status`, `Signature` all empty.
  - **`0.00 INR` tax** on a ₹2,500,000 Indian invoice (no 18% GST, HSN code, GSTIN, or CGST/SGST/IGST split — contradicting `G-MSA.pdf` Section 1).
  - **Leaked internal enum:** `BILLING MODEL: UNIT_PRICE` printed directly on the invoice.
  - **Inconsistent number formatting:** `2500000.00` (no commas) in line table vs `2,500,000.00` (with commas) in summary.

---

## 8. Security, Access Control, Tenant Isolation & Answer Leaks

1. **RLS is completely bypassed:**
   - `147 / 149` tables have `ENABLE` + `FORCE` Row-Level Security and `147` policies.
   - **HOWEVER**, DB role `scc_mock` has **`rolsuper = t`** and **`rolbypassrls = t`**.
   - Live proof: setting `app.current_tenant_id = '00000000-0000-0000-0000-000000000001'` (fake tenant) still returned **all 173 contracts** and **all 50 suppliers**.
2. **Zero API authentication anywhere:**
   - With no auth headers:
     - `GET /api/v1/v4/events` → **`200 OK`**
     - `GET /api/v1/v4/browse/domains` → **`200 OK`**
     - `GET /api/v1/changes` → **`200 OK`**
     - `GET /api/v1/admin/status` → **`200 OK`**
3. **Leaked scenario IDs inside live enterprise source records (5 hits):**
   - `maintenance.work_orders`: **`WO-S07-001`**
   - `quality.warranty_claims`: **`WC-G02-001`**
   - `finance.credit_entitlements`: **`ENT-A01-001`**
   - `finance.credit_recovery_events`: **`EML-A01`**, **`CN-A01-001`**

---

## 9. API Surface & Dual-Generation Sprawl

- Live `/openapi.json` exposes **54 endpoints** mixing two generations:
  - **Legacy:** `/api/v1/admin/doc-maker/*`, `/api/v1/admin/doc-library/*`, `/api/v1/admin/lifecycles/*`, `/api/v1/admin/synth/*`, `/api/v1/admin/events`, `/api/v1/admin/clock/*`, `/api/v1/changes`, `/api/v1/{prefix}/{resource}`.
  - **v4:** `/api/v1/v4/browse/*`, `/api/v1/v4/events/*`, `/api/v1/v4/clock/advance`, `/api/v1/v4/config/*`, `/api/v1/v4/contracts/{contract_id}/bundle`, `/api/v1/v4/documents/{document_id}/download`, `/api/v1/v4/generate`, `/api/v1/v4/schema/status`.
- **No typed read-only v4 source-system APIs** for ERP, QMS, EAM, Trade, Risk, or FX — only a raw generic table browser (`/api/v1/v4/browse/{schema}/{table}`).
- Frontend root (`http://127.0.0.1:5173/`) responds **`200 OK`**.

---

## 10. Documentation Honesty Gaps (`README.md` vs Live Reality)

| Claim in `README.md` | Actual Live Behaviour |
|---|---|
| *"Real formatted `.docx` contracts & amendments stored with SHA-256 hashes"* | Missing on disk; download endpoint returns **`HTTP 404`**. |
| *"Row-Level Security (`ENABLE` + `FORCE`)"* | Bypassed by `scc_mock` (`rolsuper = t`, `rolbypassrls = t`). |
| *"independent business clock"* | Event triggers stamp host wall-clock time (`2026-12-29`). |
| *"Idempotent Events"* | Single-use global `event_key`s — cannot fire a second time for another entity. |
| *"14-section Multinational Configuration Catalog"* | Multiple advertised knobs are never read by `generator/`. |

---

## 11. What Actually Passed (Fairness Summary)

The following checks passed cleanly with **0 defects**:
- **Architecture & boundaries:** 13 source schemas cleanly separated; SCC-owned schemas (`integration`, `mapping`, `obligation`, `evidence`, `assurance`, `monitoring`, `configuration`, `analytics`) excluded from source DB.
- **Entity & catalog naming:** Realistic supplier names (`BremTech Precision LLC`, `Kestrel Stamping S.A. de C.V.`, `Nordic Freight Systems GmbH`, `MagnaCore Castings K.K.`) and 120 unique automotive part descriptions.
- **Contract lifecycle statuses:** `draft_unsigned` (8), `pending_approval` (6), `executed` (48), `rejected` (5), `disputed` (4), `superseded` (4).
- **Incoterms variety:** `DDP` (52), `FCA` (50), `FOB` (39), `DAP` (32).
- **Accounting & GRN math (`0` errors):** `inv_total_math_broken`, `inv_subtotal_vs_lines_broken`, `grn_qty_math_broken`.
- **Date ordering (`0` errors):** `inv_before_po`, `due_before_inv`.
- **Payment discipline (`0` errors):** `overpaid_invoices`, `paid_on_hold_or_disputed`, `inv_paid_but_no_payment_row`, `inv_posted_with_payment_row`.
- **Currency consistency (`0` errors):** `inv_currency_mismatch_po`, `pay_currency_mismatch_inv`.
- **Country tax codes:** `DE VAT_19` (19%), `IN GST_18` (18%), `JP JCT_10` (10%), `MX IVA_16` (16%), `US SALES_TAX_MI` (6% — see direct-material exemption note above).
- **Legacy contract template quality:** `G-MSA.pdf` reads like a credible automotive supply agreement.

---

## 12. Items Not Destructively Tested (Still Unverified)

Intentionally skipped to avoid wiping or altering the running DB:
- Bit-for-bit **determinism** across repeated same-seed runs
- **Safe reset** covering both PostgreSQL and disk storage (no orphan/missing files)
- **Duplicate / out-of-order / late event replay**
- **`v4_full_scale` stress test** (`10,000+` suppliers / `30,000+` contracts) — generation time, DB/disk footprint, cursor/pagination performance
- Full interactive **frontend UI click-through audit** across every Control Center tab

---

## 13. Prioritized Remediation Roadmap

### P0 — Showstoppers (Must Fix Before Any Demo or Test)
1. **Persist generated v4 documents to disk** so `/api/v1/v4/documents/{id}/download` returns real bytes matching SHA-256 hashes (eliminate `404`s).
2. **Enforce real RLS** by connecting application/source queries through a **non-superuser, non-`BYPASSRLS`** role, and prove a fake tenant gets `0` rows.
3. **Enforce API authentication** (read-only `SOURCE_API_KEY` for source APIs; separate `ADMIN_API_KEY` for mutations/events/generation).
4. **Strip leaked scenario IDs** (`S07`, `G02`, `A01`, etc.) out of enterprise business numbers and references.

### P1 — Core Product Wiring
5. **Wire `backend/app/v4/generator/` to honor config knobs:** `po_lines_per_po`, `pos_per_contract_per_year`, `split_delivery_ratio`, `short_delivery_ratio`, `stale_price_invoice_ratio`, `overbilled_qty_invoice_ratio`, `tariff_measure_count`, `work_orders_per_contract_per_month`, `document_formats`, `revoked_cert_ratio`, `beneficial_ownership_depth`.
6. **Populate operational domains proportionally** (`maintenance`, `quality`, `trade`, `risk`, `communication` with real `body_ref` content) instead of 1-row placeholders.
7. **Fix domain routing:** Route `maintenance` and `logistics` contracts through `service_entries` / service acceptance — never `goods_receipts`. Populate `source_record_key` on all transactional entities.
8. **Fix event engine & synthetic clock:** Stamp every event with the synthetic business clock (never `datetime.now(timezone.utc)`), replace one-shot global `event_key`s with parameterized repeatable events, generate real new file bytes/SHA-256 on DMS replacement, and add shop-floor/commercial triggers.
9. **Add config-to-DB integrity tests** so preset claims cannot silently drift from generated data again.

### P2 — Realism, API Cleanliness & Documentation
10. **Fix financial realism:** FX-scale `rebate_programs` thresholds by currency, raise credit entitlements to realistic automotive values, generate 2 years of distinct `SPOT` + `AVG_MONTHLY` FX rates per provider, and model US direct-material tax exemptions.
11. **Fix automotive depth:** Populate `holidays` in `site_calendars`, add DoA approval tiers, staggered PO release schedules, multiple UOM conversions, varied PPAP statuses, depth-2 beneficial ownership, and fix `INV-2026-0720.pdf` blank fields/GST/enum leak.
12. **Clean up dual-generation APIs:** Separate legacy endpoints from v4 and expose typed read-only v4 source-system endpoints (not just raw table browse).
13. **Diversify & localize v4 clauses** (remove copy-paste `CL-SVC-01`/`CL-TRD-01` from irrelevant contracts; align clause language with `document_assets.language`; populate the 41 clause-less docs).
14. **Update `README.md`** so every claim reflects verified runtime behaviour.

### P3 — Sign-Off Re-Audit
15. Run determinism, safe reset, duplicate/late replay, `v4_full_scale` benchmark, and full UI click-through in a disposable DB before requesting re-review.
