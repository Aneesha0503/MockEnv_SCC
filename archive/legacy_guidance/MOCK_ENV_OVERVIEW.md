# Kaveri Auto Works (`KAW`) — Mock Environment Overview & Schema v2 Plan

This document summarizes the current state of the SCC Mock Manufacturing Enterprise Environment, the engineering rationale behind its design, and the planned changes captured in the **Schema v2 draft** ([`scc-handoff/schema_v2/`](scc-handoff/schema_v2/README.md)).

> **Status note:** The running backend and Alembic migrations still use **Schema v1** (`004_recovery` head, 39 tables across 8 schemas). **Schema v2** is currently a draft DDL package for review and has **not** been applied to the backend or migrations yet.

---

## 1. What We Have Done

### 1.1 Active Baseline (Stages 01–05 on Schema v1)

We built an independently executable, Docker Compose–backed mock manufacturing enterprise for the fictional **Kaveri Auto Works (`KAW`)** (two Indian automotive plants, INR pre-tax):

| Layer | What Is Implemented | Key Locations |
|---|---|---|
| **Database (v1)** | PostgreSQL 15+ managed by Alembic revisions `001_core` → `002_goods` → `003_services` → `004_recovery` (**39 tables across 8 schemas**: `reference`, `erp`, `clm`, `qms`, `eam`, `wfm`, `dms`, `control`). Optional `005_optional.sql` (2 tables: `eam.operating_windows`, `eam.downtime_events`) is deferred. | [`backend/migrations/versions/`](backend/migrations/versions/), [`scc-handoff/schema/`](scc-handoff/schema/README.md) |
| **Backend API** | Single FastAPI modular monolith with separate **read-only source API** (`SOURCE_API_KEY`) and **admin/control API** (`ADMIN_API_KEY`), strict CORS, error envelopes, and DB-enforced reset guards. | [`backend/app/main.py`](backend/app/main.py), [`backend/app/api/`](backend/app/api/) |
| **Stage 01 — Goods Vertical** | Canonical goods fixtures (`SUP-001`, `CON-001`, `CV-001`/`CV-002`, `PO-1001`, `GR-1001`, `QI-GR-1001`, `INV-1001`), private `control.contract_facts` with canonical JSON hashing, and 5 deterministic PDFs. | [`backend/app/generation.py`](backend/app/generation.py), [`backend/app/documents.py`](backend/app/documents.py) |
| **Stage 02 — Quality, Events & Clock** | Quality rejections & linked replacement requests/receipts, synthetic business clock (pause/resume/advance), persistent idempotent event engine with retry/lease, and local EML mailbox with SHA-verified MIME attachments. | [`backend/app/events.py`](backend/app/events.py) |
| **Stage 03 — Services Vertical** | EAM assets/work orders/completions, WFM resources/assignments/time entries/approvals, ERP service entries (`SES`), and `ADD_SERVICE_APPROVALS` dynamic event with rendered approval evidence. | [`backend/app/generation.py`](backend/app/generation.py), [`backend/app/events.py`](backend/app/events.py) |
| **Stage 04 — Rebate & Recovery Vertical** | 12 dated paid steel invoices summing to ₹25,000,000 in the eligible 2025 window (plus open out-of-period `INV-3013`), claims, settlement agreements, credit notes, and explicit credit applications (pre-existing ₹300k applied + event-driven approval/settlement/issuance/application). | [`backend/app/generation.py`](backend/app/generation.py), [`backend/app/events.py`](backend/app/events.py) |
| **Stage 05 — Config, Templates & Hardening** | Immutable versioned configs (`CANONICAL` and bounded `CUSTOM_GOODS` generator producing isolated `CUS-E<epoch>-*` records), protected template revision saving (placeholder validation + optimistic locking), and hardened incremental cursor API (`GET /api/v1/changes` with `422 INVALID_CURSOR` and `409 RESET_REQUIRED`). | [`backend/app/services.py`](backend/app/services.py), [`backend/app/custom_goods.py`](backend/app/custom_goods.py), [`backend/app/api/source.py`](backend/app/api/source.py) |
| **Control Center UI** | React + TypeScript + Vite frontend with memory-only `ADMIN_API_KEY` unlock. Includes Overview, Config (Canonical + Custom Goods), Templates, Events/Mailbox, Explorer, Doc Maker, and Document Library pages. | [`frontend/src/pages/`](frontend/src/pages/) |
| **Verification** | Reference fixture/config validators, pytest suite against real PostgreSQL, live smoke script (`smoke_live.py --stage 5 --reset`), frontend build check, and Playwright UI verification. Stage reports recorded under [`docs/progress/`](docs/progress/). | [`scc-handoff/verification/`](scc-handoff/verification/), [`docs/progress/STAGE_05.md`](docs/progress/STAGE_05.md) |

### 1.2 Additional Modules Added Beyond Stage 05

- **Document Maker Engine** ([`backend/app/doc_maker/`](backend/app/doc_maker/README.md)): Deterministic DOCX/PDF contract and evidence document generator built on the unchanged supplied libraries:
  - `SCC_Contractual_Knowledge_Library_v0.2/` (36 obligation families, 37 semantic variants — 15 pilot active by default, 12 selection constraints).
  - `SCC_Document_Template_Library_v0.1/` (82 native DOCX layouts across 51 profiles: 47 contract / 26 profiles, 35 evidence / 25 profiles).
  - 12 of 26 contract profiles currently have full business-ready rules/content blocks/schedule bindings; all 25 evidence profiles (`E01`–`E25`) are dynamically mapped. Uses LibreOffice headless for PDF conversion (never fabricates a substitute PDF if `soffice` is absent).
- **Lifecycle & Manual Trigger Registry** ([`backend/app/lifecycles/`](backend/app/lifecycles/__init__.py), [`backend/app/api/lifecycles_admin.py`](backend/app/api/lifecycles_admin.py)): Phase 2 story catalog, eligible triggers per state, and evidence bridge for manually driving reusable business story lifecycles.
- **Synthetic Transaction Generator** ([`backend/app/synth_generator.py`](backend/app/synth_generator.py), [`backend/app/api/synth_admin.py`](backend/app/api/synth_admin.py)): Phase 3 deterministic generator driven strictly by `contract_facts.json` packs to produce interconnected PO → ASN → GRN → QI → Invoice → Payment, WO → Roster → Timesheets → SES → Invoice, rebate, and equipment/warranty lifecycles.

---

## 2. Why We Have Done It This Way

These choices follow [`scc-handoff/DECISIONS.md`](scc-handoff/DECISIONS.md) and [`scc-handoff/ARCHITECTURE.md`](scc-handoff/ARCHITECTURE.md):

1. **Strict boundary with SCC.** The mock environment only generates, maintains, and exposes *enterprise source evidence*. It never implements compliance verification, obligation extraction, findings, exposure calculations, or recovery decisions. Expected scenario outcomes stay isolated in test oracles and are never exposed via source APIs.
2. **Fictional, self-contained enterprise.** `KAW` is synthetic (INR only, pre-tax in v1; no real company data, credentials, SAP integration, or real email). This keeps the repo safe, reproducible, and free of external dependencies or paid services.
3. **Modular monolith over microservices.** One FastAPI service, one PostgreSQL database with logical schemas (`reference`, `erp`, `clm`, `qms`, `eam`, `wfm`, `dms`, `control`), and one React UI. PostgreSQL is the sole authoritative state store—no message broker, no ephemeral in-memory source of truth.
4. **Private contract facts vs. public CLM.** The contract generator persists typed private facts (`control.contract_facts`) alongside rendered public documents (`dms.documents` + `clm.contract_versions`). Public APIs never leak document-only clauses or structured extraction results, preserving a realistic document-ingestion challenge for SCC.
5. **Immutability and historical fidelity.** Config edits create new revisions; contract amendments create new versions with non-overlapping effective dates rather than overwriting history; rendered documents are immutable and verified by SHA-256 checksums.
6. **Deliberate business discrepancies are preserved, not "fixed".** Source-internal integrity (FKs, sums, chronology, atomic writes) is strictly enforced, while contractual discrepancies (stale PO price referencing v1, rejected goods still billed, SES broader than WFM time evidence) are intentional test evidence.
7. **Deterministic financial & temporal correctness.** Monetary values use `Decimal` / `NUMERIC` quantized half-up to `0.01`. The synthetic clock is decoupled from host wall-clock time. Invoices, approvals, holds, payments, credit notes, and credit applications are kept distinct so entitlements are never conflated with realized recoveries.
8. **Safe, reproducible concurrency & integration.** A single PostgreSQL advisory transaction lock serializes source mutations (generation, events, reset) so `control.source_changes` receives a strictly ordered sequence cursor per `epoch`. Read-only source access (`SOURCE_API_KEY`) and mutating admin access (`ADMIN_API_KEY`) are strictly separated. Destructive reset requires matching `expected_epoch`, exact confirmation string `"RESET KAW MOCK"`, and a verified non-forbidden `MOCK_DB_NAME`.
9. **MVP-first sequencing.** Schema v1 deliberately narrowed the earlier 88-table logical catalog down to 39 tables so canonical vertical slices (Stages 01–05) could be implemented, tested, and demoed quickly before expanding the schema.

---

## 3. What We Are Planning to Change (Schema v2 Plan)

The draft **Schema v2** DDL in [`scc-handoff/schema_v2/`](scc-handoff/schema_v2/README.md) (with an interactive ERD at [`KAW_Schema_v2_ERD.html`](scc-handoff/schema_v2/KAW_Schema_v2_ERD.html)) expands the database from **39 tables across 8 schemas (v1)** to **70 tables across 9 schemas (v2: 62 business + 8 `control` tables)** to model richer manufacturing, procurement, quality, tax/AP, and document-linkage workflows.

> Schema v2 has **not** been applied yet. Moving to it requires an explicit approval/migration plan, updated Alembic migrations, ORM models, serializers, API endpoints, generators, and test suites.

### 3.1 Schema-by-Schema Comparison (v1 → v2)

| Schema | v1 Tables (Active, excl. `005_optional`) | v2 Tables (Draft) | Key Additions & Structural Changes |
|---|---:|---:|---|
| **`reference` → `mdm`** | 2 (`plants`, `items`) | **8** | Renamed `reference` to `mdm`. Added `companies`, `storage_locations`, `cost_centers`, `uom_conversions`, `tax_codes`, `product_variants`. Enriched `plants` (incl. `plant_gln`) and `items` (incl. `oem_number`, `procurement_type`). |
| **`pp`** *(new)* | 0 | **7** | New Production Planning schema: `production_plans`, `bom_headers`, `bom_lines` (`MAKE`\|`BUY`), `mrp_runs`, `mrp_requirements`, `production_orders`, `part_sourcing_map`. |
| **`clm`** | 2 (`contracts`, `contract_versions`) | **6** | Added `contract_lines`, `statements_of_work`, `sow_lines`, and `contract_status_history`. |
| **`erp`** | 14 | **22** | **Supplier master:** added `supplier_sites` (incl. `gln`), `supplier_scorecards`, `approved_suppliers` (AVL with `quota_pct` and `supplier_mpn`).<br>**Procurement:** added `purchase_requisitions` and `pr_lines`; added `po_lines.part_sourcing_map_id` and `sow_line_id` FKs.<br>**Receiving & SES:** split single `receipts` table into `goods_receipts` + `goods_receipt_lines` (supporting `102` reversal movements); split `service_entries` into `service_entries` + `service_entry_lines`.<br>**AP:** broadened `invoices` / `invoice_lines` for line-level 3-way match (`po_line_id` + `receipt_line_id` or `service_entry_line_id`, nullable `invoices.po_id` for multi-PO invoices) and TDS withholding fields on payments.<br>**Recovery:** added `credit_note_lines`. |
| **`qms`** | 3 (`inspections`, `replacement_requests`, `replacement_receipts`) | **5** | Added `inspection_measurements` and `non_conformance_reports` (`NCR`). |
| **`eam`** | 3 (`assets`, `work_orders`, `completions`) *(+2 deferred in `005_optional`)* | **6** | Added `functional_locations`; promoted `operating_windows` and `downtime_events` into the main schema. |
| **`wfm`** | 4 (`resources`, `assignments`, `time_entries`, `time_approvals`) | **4** | Retained same 4 tables with enriched structure. |
| **`dms`** | 4 (`documents`, `document_links`, `emails`, `email_attachments`) | **4** | Retained same 4 tables with enriched metadata. |
| **`control`** | 7 (`config_versions`, `template_versions`, `runs`, `contract_facts`, `source_changes`, `events`, `event_actions`) | **8** | Added `control.event_links` for explicit event-to-record linkage. No business table may hold a FK into `control.*`. |
| **Total** | **39 active** *(+2 optional)* | **70** *(62 business + 8 control)* | **6 ordered SQL files** (`001_reference_and_control.sql` → `006_recovery_and_dms.sql`). |

### 3.2 Major Functional & Data-Model Changes Planned in v2

1. **Full manufacturing planning chain (`pp` + `mdm`).** Adds vehicle/product variants, multi-level BOMs (`MAKE`/`BUY` without subcontracting), MRP runs/requirements linking to production orders or PRs, and `part_sourcing_map` connecting engineering parts to procurement lines.
2. **Richer master data & supplier governance.** Introduces legal `companies`, `storage_locations`, `cost_centers`, `uom_conversions`, `tax_codes` (moving beyond strictly pre-tax flat items), `supplier_sites`, `supplier_scorecards`, and an Approved Vendor List (`approved_suppliers`) with quota splitting (`quota_pct` summing to `100.00`).
3. **Structured contract decomposition.** Moves from header/version-only contracts to explicit `contract_lines`, `statements_of_work`, `sow_lines`, and auditable `contract_status_history`, while keeping `control.contract_facts` private.
4. **Requisition-to-Pay & header/line symmetry.** Adds PRs/PR lines, splits GRN and SES into header + line tables, and supports GRN reversal movements (`movement_type = '102'`).
5. **Line-level 3-way matching & multi-PO invoices.** Relaxes v1's "one PO per invoice" constraint by making `invoices.po_id` nullable and linking each `invoice_line` to `po_line_id` + `receipt_line_id` (goods) or `service_entry_line_id` (services). Payments explicitly track gross amount, TDS withheld, and net amount.
6. **Deeper quality & maintenance evidence.** Adds granular `inspection_measurements`, `non_conformance_reports`, `functional_locations`, and folds `operating_windows` / `downtime_events` into the standard schema.
7. **New cross-table invariants to enforce in service/tests:**
   - `pp.bom_lines.procurement_type` matches `mdm.items.procurement_type` (`MAKE` or `BUY`).
   - `pp.mrp_requirements` action types match item procurement type (`PRODUCTION_ORDER` → `MAKE`, `PURCHASE_REQ` → `BUY`).
   - `erp.approved_suppliers.quota_pct` sums to `100.00` across active `APPROVED` suppliers per `(plant_id, item_id)` window when quota splitting is used.
   - `erp.po_lines` referencing `pr_lines` preserve item/UOM compatibility; `sow_line_id` matches `SERVICE` items and parent `statements_of_work.supplier_id`.
   - `erp.goods_receipt_lines` accept `GOODS` items only; `102` reversal GRNs reference an earlier posted GRN line.
   - Sum of `payment_applications.amount` + `credit_applications.amount` ≤ `invoices.total`; payment net = gross − TDS withheld.
   - Zero foreign keys from any business schema into `control.*`.

---

## 4. Key References

- Active baseline & decisions: [`scc-handoff/DECISIONS.md`](scc-handoff/DECISIONS.md), [`scc-handoff/ARCHITECTURE.md`](scc-handoff/ARCHITECTURE.md), [`scc-handoff/ROADMAP.md`](scc-handoff/ROADMAP.md)
- Active Stage 05 completion report: [`docs/progress/STAGE_05.md`](docs/progress/STAGE_05.md)
- Draft Schema v2 DDL & ERD: [`scc-handoff/schema_v2/README.md`](scc-handoff/schema_v2/README.md), [`scc-handoff/schema_v2/KAW_Schema_v2_ERD.html`](scc-handoff/schema_v2/KAW_Schema_v2_ERD.html)
- Document Maker engine: [`backend/app/doc_maker/README.md`](backend/app/doc_maker/README.md)

---

## Appendix A — Full `scc-handoff/DECISIONS.md`

> Source: [`scc-handoff/DECISIONS.md`](scc-handoff/DECISIONS.md) (verbatim)

### Decisions, boundaries and delegated details

Fixed for this handoff (recommendation based on prior alignment, not claims about Toyota):
1. Fictional **Kaveri Auto Works** (KAW), two fictional Indian automotive plants; INR only, pre-tax; real-company Toyota merely public context. No actual Toyota schemas/terms/data/branding. Contract template language is original synthetic evidence, not legal advice.
2. One mock PostgreSQL database with schemas reference, erp, clm, qms, eam, wfm, dms, control. SCC separate. One API + UI + optional process for persistent events; no microservice split.
3. Contract generator persists private structured contractual facts and rendered source documents before downstream generation. Public CLM does not expose document-only terms. Business facts and public documents share version; historical contract terms do not change in place. No arbitrary database editing.
4. Controlled scenarios first, exact test oracle isolated. Background generation only after core stories pass. Initial fixed identities and values are fixtures not real transactions.
5. Pre-tax INR, fixed currency/UOM per line, no tax, currency conversion, inventory valuation, scheduling optimization, multi-buyer contracts, actual SAP integration, production controls, real email. One PO per invoice; each invoice line has one PO line, optional specific service entry; goods comparison uses cumulative PO/receipt/inspection context. No full many-to-many receipt billing or line independent partial service invoices in this MVP. Model generalizes later.
6. Approved invoice vs payment vs credit issue vs credit application distinct. Credits realized only via explicit applications in this mock; no claim of real recoveries. Paid eligible spend basis for rebate fixture, amount net of applicable credits if in period; supplied fixture avoids adjustments to eligible spend. Claim period and payment allocation dates required.
7. Core story fixtures G01, G02/03, S01/02, R01/R03. G04/G05, S03/S04, R02 added after core in Stage 06. UC4 deferred entirely; retain dates, currency and source extension.
8. Configuration changes create version, apply to future runs or future events; live contracts immutable except amendment. Reset explicit. UI no pipeline builder, no generic arbitrary formula/code, no uncontrolled text on contract facts used in amount calculations.
9. Stage reports auto verification; no approval of minor details. Stage request is authorization only for that stage.
10. Basic source API local read token, separate admin token. No open CORS except configured frontend origin. No direct SCC DB writes. Stable sequence cursor with epoch; source updates serialized by one DB advisory transaction lock; no message broker.

Agent may choose: compatible pinned versions; exact component styling; local package layout adapting repo; ORM model names; test runner/browser setup; PDF renderer alternative if bytes/content and invariants verified; logging format; optional indices. Cannot change business constants, record grains, source ownership, API response shapes, scope or stage gate without reason and explicit reporting.

Reference context: official Toyota Production System page https://global.toyota/en/company/vision-and-philosophy/production-system/ describes JIT and quality/abnormality principles; public agreement structure references https://www.sec.gov/Archives/edgar/data/1326730/000119312514339250/d730478dex101.htm and https://www.gov.uk/government/collections/the-mid-tier-contract. No copied agreements or claim of actual company practice. Prior SCC docs remain context. This baseline narrows prior 88-table logical catalog to what the fixture stories need; schema extensions only when a concrete story requires them.

---

## Appendix B — Full `scc-handoff/ARCHITECTURE.md`

> Source: [`scc-handoff/ARCHITECTURE.md`](scc-handoff/ARCHITECTURE.md) (verbatim)

### Architecture and execution contracts

```mermaid
flowchart TD
 U[Control Center] --> A[Admin REST + validated configuration]
 A --> CG[Contract generator]
 A --> BG[Business generator]
 A --> EV[Event runner and synthetic clock]
 CFG[(Versioned config/templates)] --> CG
 CFG --> BG
 CG --> F[(Private generated contract facts)]
 F --> BG
 CG --> DMS[(Public CLM metadata + documents)]
 BG --> SRC[(ERP, QMS, EAM, WFM facts)]
 BG --> DOC[Business document renderer]
 DOC --> DMS
 SRC --> EV
 EV --> BG
 EV --> DOC
 SRC --> API[Read-only source API]
 DMS --> API
 API --> SCC[Independent SCC]
 SRC --> U
 DMS --> U
```

One FastAPI service serves routes and calls domain services. One worker process or controlled scheduler executes jobs, using the same services. DB remains the source of truth; no ephemeral in-memory authoritative state. React UI invokes admin/control endpoints and reads source endpoints; do not mix control DTOs with source DTOs.

#### Repository layout (adapt existing, no unnecessary rewrites)
```
backend/app/{main,settings,db,models,api,services,generation,events,documents}.py
backend/migrations/
backend/tests/
frontend/src/{pages,components,api}/
storage/ (mounted private data; never commit)
docs/progress/
scc-handoff/ (immutable baseline)
compose.yaml
.env.example
```
Compose services db, backend, frontend, optionally worker (same backend image). Default ports backend 8080, UI 5173; db 5432 mapped locally only if needed. Env MOCK_DB_URL, MOCK_DB_NAME (default scc_mock), SOURCE_API_KEY, ADMIN_API_KEY, STORAGE_ROOT, FRONTEND_ORIGIN. Separate source/admin keys, bind loopback. .env.example only placeholders, fail on identical tokens or missing required settings. Source API auth does not imply DB access. Admin controls cannot reach unrelated DBs or paths.

#### Data lineage
1. Save validated immutable config revision, template version; initialize run and seed identities.
2. For each contract version create private typed facts + draft rendered document, register CLM metadata and document version. Persist source public facts & private facts together. Facts include all relevant prices, deadlines, clauses and rates; version accessible only internally. Public metadata contains executed and effective dates, references, not extraction results.
3. Business generator consumes a specific persisted version and actual prerequisite records. Distinguish effective contract version selected by date from PO cited version; intentional stale PO config can reference v1 while effective v2 applies.
4. Create source facts (PO → receipt/inspection OR service acceptance → invoice/allocations → payment/credit); source fields must be internally consistent. Deliberate divergence from contract eligibility is not a data-integrity defect. Amounts Decimal, quantize INR line amount half-up to 0.01; sum rounded lines. No tax. Positive amounts/durations, no negative reversal unless explicitly supported in Stage 06.
5. Render document from persisted facts; use exact source IDs and amounts, document-only clauses in contract. Staged file under safe root; atomic rename to immutable path and checksum. DB commit and filesystem are not one atomic transaction: write file before DB commit, roll back metadata on failure; orphan sweeper only under known mock run storage directory, never remove arbitrary files. Serving verifies path, existence and hash. No ordinary source writes on failed transaction.
6. Insert public changes and internal events transactionally with source writes; event consumer retries idempotently. Business clock on run, not system audit time. Only one source mutator at once via transaction advisory lock (same fixed key across generator/event/reset); ordered change sequence allocated within locked transaction. Retain changes across stages, reset increments epoch and invalidates old cursors. Stage 01 full API snapshot sufficient, log changes from first write; Stage 05 validates cursor behaviour.
7. Trigger engine handles only listed events/actions. Event rules are validated config, not executable user code. For a source invoice creation, emit business event; invoice document generated first or rule waits on committed document reference. Stable unique execution key (epoch, event_id, rule_revision, action). No real email. Event in-progress lease + retry bounded, all domain writes protected by idempotency key and unique refs; on retry don't create duplicates. Pause stops future execution, advance time is explicit, no host time-driven business changes by default.
8. Control config edits create new versions; draft invalid input not activated. Initial run config snapshot fixed, future event rules can use a separately versioned active config revision; old scheduled events retain their bound revision. Config/template defaults never rewrite persisted contracts or business records. Full reset destructive only if explicitly confirmed with verified database identity, STORAGE_ROOT and run epoch; reset source rows in transaction, archive event/run status and remove files only under approved old epoch root, no truncate outside mock. Source APIs return reset-required on cursor mismatch.

#### Ownership
Reference/ERP own supplier, plant, item. CLM owns published contracts/versions. Private control facts not visible from source API. ERP owns PO, physical receipt (QMS accepts/rejects), service acceptance (EAM/WFM support), invoices, AP controls, payment/credit and commercial claims. QMS owns inspections and replacement links. EAM owns assets, work orders and completion; WFM owns resources/time approval; DMS owns source document bytes and links. Control owns config/clock/jobs/events/change ledger/oracle isolation. SCC owns all compliance calculations/findings, not here.

#### Validation levels
Configuration errors: reject before start. Source-internal integrity: transaction fail and rollback, report error. Business divergence against contractual terms: intentional and permitted (e.g., stale price, quality rejected yet billed, approved SES broader than time evidence). Do not “repair” these into compliant records. Oracle used only by tests. No data validated as production truth; scenario precision and test gates verify synthetic scope.

---

## Appendix C — Full `scc-handoff/schema_v2/README.md`

> Source: [`scc-handoff/schema_v2/README.md`](scc-handoff/schema_v2/README.md) (verbatim)

Draft PostgreSQL 15+ DDL for review. **Does not modify the active v1 schema (`scc-handoff/schema/`), Alembic migrations, or running backend.**

### Application Order (Fresh PostgreSQL Database)
1. `001_reference_and_control.sql` — 9 schemas, `mdm` (8 tables incl. `product_variants`, `plants.plant_gln`, `items.oem_number`), `control` (7 tables; `contract_facts` added in file 2)
2. `002_clm.sql` — `erp` supplier master/sites/scorecards/AVL (4, incl. `supplier_mpn` & site `gln`), `clm` contracts/versions/lines/SOW/SOW lines/history (6), `control.contract_facts` (1)
3. `003_pp.sql` — `pp` Production Planning (7): `production_plans`, `bom_headers`, `bom_lines` (`MAKE`|`BUY`), `mrp_runs`, `mrp_requirements`, `production_orders`, `part_sourcing_map`
4. `004_procurement_and_maintenance.sql` — `eam` (6), `erp` PR/PO (4, incl. `po_lines.part_sourcing_map_id` FK), `wfm` (4)
5. `005_receiving_quality_and_ap.sql` — `erp` GRN (2), `qms` (5), `erp` SES (2), `erp` AP (5)
6. `006_recovery_and_dms.sql` — `erp` recovery (5), `dms` (4)

Total: **70 tables across 9 schemas** (62 business tables + 8 `control` tables).

### Key Cross-Table Invariants to Verify (Beyond SQL `CHECK`)
- `pp.bom_lines.procurement_type` matches `mdm.items.procurement_type` (`MAKE` or `BUY` only; no subcontracting).
- `pp.mrp_requirements` with `action_type = 'PRODUCTION_ORDER'` link to `MAKE` items; `'PURCHASE_REQ'` link to `BUY` items.
- `erp.approved_suppliers.quota_pct` sums to `100.00` across active `APPROVED` suppliers for the same `(plant_id, item_id)` window (when quota splitting is used).
- `erp.po_lines` referencing `erp.pr_lines` match item/UOM compatibility; `po_lines.sow_line_id` matches `SERVICE` items and parent `clm.statements_of_work.supplier_id`.
- `erp.goods_receipt_lines` accept `GOODS` items only; reversal GRNs (`movement_type = '102'`) reference an earlier posted GRN line.
- `erp.invoice_lines` support line-level 3-way match (`po_line_id` + `receipt_line_id` for goods, or `service_entry_line_id` for services). Multi-PO invoices leave `invoices.po_id` nullable.
- Sum of `payment_applications.amount` + `credit_applications.amount` ≤ `invoices.total`; payment net amount = gross − TDS withheld.
- No business table holds a foreign key into `control.*`.

