# SCC v4 Mock Manufacturing Enterprise — Manager's Blueprint, Real-World Flows & Remediation Guide

- **Author Persona:** Veteran Automotive Manufacturing Manager (20+ years across OEM/Tier-1 plants, Purchasing, SQE, EAM, Finance/AP, Trade Compliance & ERP/QMS operations)
- **Companion Audit:** [`SCC_v4_Manager_Review_Findings.md`](./SCC_v4_Manager_Review_Findings.md)
- **Purpose:** Translate real automotive enterprise mechanics (*what happens, when, in what order, who owns it, and what evidence it leaves behind*) into a **practical, believable mock environment** — without over-engineering a full SAP clone.

---

## 1. Manager's Philosophy: Building a *Smart* Mock Environment

Before you write a single line of code, adopt one rule:

> **You are not building an ERP. You are building a believable enterprise crime scene — and a believable normal workday around it.**

That means:
- **Fake the right things** (use synthetic companies, scripted historical distributions, deterministic random seeds, lightweight `.docx`/`.pdf`/`.eml` generation, and local storage).
- **Never fake the things SCC actually evaluates** (tenant isolation, read-only source APIs, real file bytes/SHA-256, effective dating, goods vs. service separation, multi-line/split transactions, synthetic clock timestamps, FX scaling, and source-system traceability).
- **Separate "Background Noise" from "Controlled Cases":**
  - ~80–85% of activity should be **ordinary, boring, compliant factory operations** (on-time deliveries, passing inspections, matched invoices, paid bills).
  - ~15–20% should be **realistic friction** — split evenly between *harmless/authorized exceptions* (approved concessions, within-tolerance rounding, valid mid-month amendments, common-name false positives) and *true discrepancies* (stale pricing, overbilling, uncompleted PM billed, expired certs, duplicate warranty charges, unsupported tariffs, overdue credits).
- **Never stamp test answers on source records.** No `S07`, `G02`, `A01`, or `C01` inside `work_order_no`, `claim_no`, `entitlement_no`, email subjects, or filenames. Store scenario mappings **only** in an isolated test-fixture manifest outside normal source APIs.

---

## 2. What to Build Real vs. What to Keep Lightweight

| Area | Must Be Real / Faithful in Mock | Fine to Keep Lightweight |
|---|---|---|
| **Documents & Storage** | Real bytes on disk matching `storage_ref` and `sha256`; new file bytes + new hash on every DMS replacement; realistic PDF/DOCX/EML/JSON matching `document_assets` metadata | Simple template-driven rendering (no Word/LibreOffice cluster needed); 3–5 clean visual templates reused cleanly |
| **Database Security (RLS)** | Separate **runtime read-only/app role** (`NOSUPERUSER NOBYPASSRLS`) from migration/admin role so RLS actually blocks cross-tenant reads | Single PostgreSQL container with shared-DB RLS (no need for multi-region DBs in mock) |
| **API Boundaries** | Read-only typed source APIs (`SOURCE_API_KEY`) strictly separated from mutation/admin/event/generation APIs (`ADMIN_API_KEY`); no leaking admin routes into SCC | Keep `/api/v1/v4/browse/*` strictly under admin for debugging only |
| **Synthetic Clock** | Single authoritative `business_time` source read by **every** event, transaction generator, and deadline check — zero `datetime.now()` in business timestamps | Storing clock state in DB table/row instead of a distributed time service |
| **Financial & Quantity Math** | `Decimal`/`NUMERIC` everywhere; FX-scaled amounts by currency; realistic automotive ticket sizes; exact allocations (partial payments, partial credits) | Representative tax tables and synthetic FX curves (don't pay for live Bloomberg/ECB feeds) |
| **Multi-Language Documents** | If metadata says `language = 'de'` or `'ja'`, at least the **headers, key clause terms, or bilingual summary** should match that language — otherwise label generated docs `en` honestly | Machine-free bilingual key-term templates or honest English-only contracts for non-US entities (very common in global automotive!) |
| **Legacy Cleanup** | One clean active v4 surface (archive or isolate legacy `KAW` / `doc-maker` / `lifecycles` endpoints behind a feature flag or separate router) | Keep `G-MSA.pdf` layout style as the design blueprint for v4 document rendering |

---

## 3. Exact End-to-End Automotive Manufacturing Flows

Every row in your database should be born as part of a **connected business story** with realistic dates and system handoffs — never randomized table-by-table.

---

### Flow 1 — Supplier Onboarding, Hierarchy, Certification & PPAP
**Systems:** Supplier MDM (`ApexERP`) → Quality (`ApexQMS`) → Trade/Risk (`MockSanctionsFeed`)

**Exact Sequence:**
1. **Parent / Group Created** (`supplier_groups` / `suppliers` with `parent_supplier_id`): e.g., a German automotive Tier-1 group with 3 legal entities (DE, MX, US) and 6 manufacturing plants.
2. **ERP Vendor IDs Assigned** (`source_record_key` per regional ERP — e.g., `SAP-EU-40120`, `SAP-NA-88211`, demonstrating `X07` duplicate/regional ERP IDs mapped to one canonical supplier group).
3. **Onboarding State (`onboarding`):** Legal, tax IDs, bank details, and beneficial ownership (depth 2: entity → holding company → UBO/parent) are recorded. Initial sanctions screening runs.
   - **Rule:** *No routine production POs are released while status = `onboarding` or `suspended`.* If you intentionally simulate a rogue PO on an `onboarding` or `probation` vendor, record a **waiver/exception or hold** — otherwise don't close normal POs against `onboarding` suppliers.
4. **Site Quality Certifications** (`supplier_certifications`): Scoped **per supplier site** (not blanket across all plants!), with standard (`IATF_16949`, `ISO_9001`, `ISO_14001`), issuing body, `valid_from`, `valid_to`, and realistic status progression (`active` → `expiring_soon` → `expired` / `revoked`).
5. **PPAP & Site-Part-Program Qualification** (`part_supplier_qualifications`): Approved at the grain **(Supplier Site × Part × Vehicle Program)** — with varied statuses:
   - `ppap_approved` (~75%)
   - `interim_approved` with expiry date (~10% — realistic launch condition!)
   - `pending_ppap` (~10%)
   - `rejected` / `expired` (~5%)
6. **Status Transitions** (`supplier_status_history`): Active → `probation` (after repeat NCRs) → `suspended` (after revoked IATF cert or confirmed sanctions hit) → reinstated or `inactive`.

**What Happens When Something Goes Wrong (Triggering Ideas):**
- *Cert expires mid-contract* → existing open POs continue receiving until a plant buyer/SQE notices (**Scenario Q02**) → supplier placed on containment/probation → email sent to Supplier Quality Manager.
- *Parent entity flagged on sanctions list* → propagates review flag to subsidiaries based on ownership % (e.g., ≥50% controlling stake vs. 15% minority stake) → human review queued (**Scenario E01 / R02 / X10**).

---

### Flow 2 — Contracting, Amendments, Authority (DoA) & DMS Document Control
**Systems:** CLM (`ApexERP`/CLM) → DMS (`ApexDMS`) → Email (`ApexMail`)

**Exact Sequence:**
1. **Master / Framework Agreement Executed:** Multi-entity, multi-site, 1–3 year effective window `[valid_from, valid_to)`. One contract can have **goods lines, service lines, milestone lines, and hybrid bundles** (`X03`).
   - **Mandatory rule:** Every contract gets a populated `source_record_key` (e.g., `CLM-2025-00142`), a real `.docx`/`.pdf` file stored on disk, and **type-appropriate clauses only** (don't slap a preventive maintenance SLA clause on a bolt supply contract, or cross-border tariff clauses on a local domestic landscaping contract!).
2. **Pricing Schedules & Commercial Terms:**
   - Base unit prices, tiered volume breaks, indexation rules (linked to `STEEL_HRC`, `ALUMINUM_LME`, `CPI_US` — with actual monthly index rows!), payment terms (`Net 30/45/60`), Incoterms (`DDP`, `DAP`, `FCA`, `FOB`), warranty duration (`12/24/36 mo`), and **FX-scaled rebate thresholds** (e.g., equivalent of $250K–$2M USD converted into local currency, NOT raw `250,000` JPY!).
3. **Delegation of Authority (DoA) Matrix:** Define explicit approval tiers in master/reference data (or realistic structured `amendment_approvals`):
   - `< $50K` → Plant Purchasing Manager
   - `$50K – $500K` → Director of Procurement
   - `$500K – $2M` → VP Procurement + Legal Counsel
   - `> $2M` or multi-year price formula change → CFO + General Counsel
   - *Now Scenario `A03` (unauthorized signatory) is genuinely verifiable:* e.g., a Plant Manager signs a $1.4M price increase alone!
4. **Amendment Lifecycle (Ordered, Immutable History):**
   - `draft_unsigned` → email negotiation happens (informal email says *"agreed to $105 starting May 1"* — **does NOT change binding contract price!**) → `pending_approval` → `approved` → `executed` (generates `AMENDMENT_EXECUTED` event in `contract_events`, new immutable DMS version, typed `amendment_changes` row with **mid-month effective date** like `2026-04-15`).
   - Also simulate: `rejected`, `disputed` (linked to `contract_disputes`), and `superseded` amendments.
   - **Critical rule:** When an amendment changes price mid-month (`X05`), **do not overwrite** the old `contract_pricing_terms` row. Close `[2025-01-01, 2026-04-15)` and insert `[2026-04-15, 2026-12-31)`.
5. **DMS Document Replacement (`X12`):**
   - When a signed PDF replaces a draft, or a corrected scan replaces a blurry/misfiled contract: **write a genuinely different file** (e.g., updated revision banner, corrected clause text, or wet-signature stamp page) with a **different `storage_ref` and a genuinely new `sha256` hash**, linked via `document_relations (supersedes)`. Keep the old version immutable forever.

---

### Flow 3 — Procure-to-Pay for Direct Goods (Physical Parts & Materials)
**Systems:** ERP (`ApexERP`) → WMS/Receiving Dock → QMS (`ApexQMS`) → AP/Finance (`ApexERP`)

**Exact Sequence (with realistic automotive timing):**
```
Day 0:   PR / MRP Requirement generated for Plant & Vehicle Program
Day 2:   PO (or Blanket Release / Call-Off Schedule: Wk1, Wk2, Wk3, Wk4) issued
           - Multi-line POs (2–5 parts per PO, matching contract & site!)
           - ~15% get a PO Change Order (qty bump or date push-out)
           - Optional UOM conversion (e.g., ordered in MT, received in KG, priced per MT)
Day 14:  Supplier ships + sends ASN (Advance Shipping Notice)
           - ~25% ship in 2–3 split deliveries (partial qty per ASN)
           - ~12% arrive late (3–21 days past schedule due_date — check site holiday calendar!)
Day 16:  Dock records Goods Receipt (GRN) — physical custody ONLY!
           - Status: received_uninspected (NOT yet accepted!)
           - Must match PO line & carry unique source_record_key (e.g., GRN-US-2026-00412)
Day 17:  Incoming Quality Inspection (~70% of receipts)
           - Measurements recorded vs. spec limits
           - Split disposition: quantity_accepted + quantity_rejected + quantity_quarantined = quantity_received
           - ~6–8% have partial rejection or quarantine → triggers Flow 5 (NCR/RTV/CAPA)!
Day 18:  Quality releases accepted qty to unrestricted stock
Day 30:  Supplier submits Invoice (1-to-1 OR consolidated across multiple GRNs/POs!)
           - Realistic invoice lags: 3–15 days after delivery
           - US direct production material invoices: tax-exempt (0% with exemption cert ref) — tax only on indirect/MRO/non-exempt or non-US VAT/IVA/GST/JCT!
Day 31:  3-Way Match Check in AP:
           - Clean match (~70%) → approved → scheduled for weekly payment run
           - Within tolerance (≤2% qty, ≤0.5% price, ~5%) → auto-approved
           - Genuine mismatch (~15–20%): stale pre-amendment price, overbilled qty (billed received instead of accepted!), duplicate invoice number, or unauthorized freight/tariff surcharge → invoice placed `on_hold` or `disputed` (with realistic hold reason!), OR realistic AP leakage where it accidentally gets `posted`/`paid`!
Day 45+: Payment Run (weekly batch, Net 30/45/60 from invoice date)
           - Paid in full (~75%) or partially paid (~15%, e.g., short-paid disputed portion)
           - Payment ref populated (`PAY-US-2026-00981`)
           - Overdue unpaid invoices remain open past `due_date`
```

**Important manager rules:**
- **Never** run `maintenance` or `logistics` POs through `goods_receipts`. Only physical goods/materials go through GRNs!
- **All 7 contract families** should generate downstream activity (`master_supply`, `framework`, `msa_sow`, `maintenance`, `logistics`, `it_saas`, `construction_capex`).
- **Populate realistic monetary amounts:** Automotive production POs typically range from **$10,000 to $500,000+** per release (scaled properly to `EUR`, `MXN`, `JPY`, `INR`).

---

### Flow 4 — Services, Maintenance & EAM Lifecycle (Zero GRNs Allowed!)
**Systems:** EAM/CMMS (`ApexEAM`) → Procurement (`ApexERP`) → Finance (`ApexERP`)

**Exact Sequence:**
```
Setup (per manufacturing plant, NOT 1 total!):
  - 5–10 critical assets per plant (Stamping Press 800T, Robotic Weld Cell, CNC Machining Center, Paint Booth, Compressor, AGV Fleet)
  - 1–2 Functional Locations per production line
  - 1–2 PM Plans per asset (monthly / quarterly / 2,000-hour intervals) with 3–5 concrete checklist tasks per plan

Execution Cycle (monthly):
Day 1:   PM Work Order generated from PM Plan (linked to Asset, Site, Maintenance Contract)
         - Populate unique source_record_key (e.g., EAM-WO-DE-2026-0118)
Day 5:   Contractor technician executes work order operations & logs task results
           - Normal path (~65%): All tasks completed + checklist/photo evidence attached
           - Uncompleted PM (~15% — Scenario S07): 2 of 5 tasks skipped/deferred, NO evidence
           - Missing evidence (~10% — Scenario M01): marked "done" with no signed log/meter reading
           - Breakdown/downtime event (~10%): unexpected asset downtime triggers corrective WO + SLA clock!
Day 6:   Technical Completion (by Maintenance Supervisor — confirms wrench turned)
           - Remember: Technical completion ≠ Contractual acceptance!
Day 8:   Contractual Acceptance (`maintenance_acceptances` — by Plant/Contract Owner)
           - Clean (~70%): Accepted
           - Held back (~15%): Tech complete, NOT contractually accepted (pending re-work or missing log!)
           - SLA breach (~10% — Scenario S03): Response/resolution exceeded contract SLA window using site's local timezone & holiday calendar!
Day 10:  Service Entry Sheet (`procurement.service_entries` + `service_entry_lines`)
           - Links to PO line (service/milestone type) + Work Order / Acceptance
           - NEVER creates a goods_receipt row!
Day 25:  Monthly Service Invoice arrives (billing PM fee + labor + spare parts)
           - Discrepancy cases: Contractor bills full monthly PM even though WO tasks were skipped, missing evidence, or acceptance was rejected!
```

**Same rule for `logistics`, `msa_sow`, `it_saas`, and `construction_capex`:**
- Logistics → Delivery/Freight Proof & `service_entries` (never warehouse GRN).
- IT/SaaS → Subscription period + seat/uptime confirmation & `service_entries`.
- Construction/CapEx → Milestone completion certificate + **retainage holdback** (e.g., 10% held until commissioning sign-off!).

---

### Flow 5 — Quality Nonconformance, Warranty & Credit Recovery Lifecycle
**Systems:** QMS (`ApexQMS`) → ERP (`ApexERP`) → Finance (`ApexERP`) → Email (`ApexMail`)

**Exact Sequence:**
```
1. Defect Detected (at incoming inspection OR on assembly line)
   → NCR opened (`NCR-DE-2026-00084`, linked to inspection, lot/batch, part, defect_code, severity)
   → Affected qty placed in `quarantined`
2. Disposition Decision:
   - Return to Vendor (RTV) → `returns_and_rejections`
   - Sort/Rework (chargeable back to supplier)
   - Use-as-is under **written Deviation Approval / Concession** (authorized exception — NOT a discrepancy!)
3. CAPA Opened (~75% of major/critical NCRs — 8D report with containment, root cause, due date)
4. Warranty Claim (if failure occurs in-service within 12/24/36 month warranty window)
   → `warranty_claims` (realistic automotive amounts: $5,000 – $150,000, NOT $83!)
   → Linked to original contract warranty clause + failure date + asset/part/lot
5. Replacement Request (`replacement_requests`, due in 7–14 days)
   → Supplier ships replacement parts (`replacement_receipts`)
   → `replacement_commercial_links`:
       - Compliant (~75%): Replacement shipped **free of charge** (zero-dollar invoice or no-charge packing slip)
       - Discrepancy (~25% — Scenario G02): Supplier accidentally sends a **billable invoice** charging full price for a covered warranty replacement!
6. Credit Entitlement (`finance.credit_entitlements`, e.g., $18,500 USD / €24,000 / ¥2,400,000)
   → Triggered by RTV, price overcharge, SLA penalty, warranty recovery, or annual volume rebate
   → Recovery lifecycle (`credit_recovery_events`, append-only!):
       `entitled` → `requested` (email sent) → `acknowledged` → `issued` (`credit_debit_notes`) → `received` → `posted` → `applied` (`credit_note_applications` against open invoice — partial OR full!)
   → Overdue scenario (**A01 / X15**): Partial credit applied (e.g., $8,000 of $25,000), deadline passes on synthetic clock, remaining **$17,000 balance** escalates to `overdue`!
```

---

### Flow 6 — Cross-Border Trade, Tariffs & Multi-Currency FX
**Systems:** Trade Feed (`MockTradeFeed`) → FX Feed (`MockFXFeed`) → ERP/AP (`ApexERP`)

**Exact Sequence:**
1. **Master Reference Feeds (Over the FULL 2-Year Horizon, NOT 1 Date!):**
   - **FX (`finance.fx_rate_sets`):** Daily `SPOT` (or weekly) + monthly `AVG_MONTHLY` rates across `2025-01-01` to `2026-12-31` for `USD/EUR`, `USD/MXN`, `USD/JPY`, `USD/INR`.
   - **Independent Providers:** `ECB_REF` and `FED_H10` must publish **slightly different, realistic rates** (e.g., 0.1%–0.5% spread — NOT identical to the 6th decimal place!).
   - **Republished Correction (`X11`):** Append `version_no = 2` with a new `published_at` timestamp (using synthetic clock!) — **never overwrite `version_no = 1`**. Preserve `fx_calculations` referencing the exact version used.
   - **Tariffs (`trade.tariff_measures`):** Populate **20+ realistic measures** covering `US`, `MX`, `DE/EU`, `JP`, `IN` across `USMCA` (0% preferential if qualified), `MFN` (2.5%–6.5%), and `SECTION_301` (additional 25% where origin = CN), with effective-date ranges (`valid_from`, `valid_to`).
2. **Cross-Border Shipment Lifecycle:**
   - Check contract **Incoterms**:
     - Under **`DDP`**, the *supplier* pays import duty & freight → if supplier adds a tariff/duty surcharge to the invoice without a pass-through clause, that's a discrepancy!
     - Under **`FCA` / `FOB`**, buyer handles import duty (or reimburses documented actuals).
   - Assign HS Classification (`trade_classifications` — expand beyond 16 codes to cover your 120 parts realistically!) → Country of Origin Determination (`origin_determinations`, e.g., USMCA qualified vs. non-originating) → Customs Valuation (`customs_valuations`) → Trade Entry (`trade_entries`) → Cost Components (`trade_cost_components`).
   - **Scenario E03 (Unsupported Tariff Surcharge):** Invoice bills a 25% tariff surcharge claiming Section 301 on a part whose verified origin is Mexico (USMCA-exempt at 0%) or using an expired tariff measure version!
   - **Scenario E04 (Incorrect FX Adjustment):** Invoice converts currency using wrong provider (`FED_H10` instead of contracted `ECB_REF`), wrong rate type (`SPOT` instead of `AVG_MONTHLY`), wrong fixing date (invoice date instead of GRN date), or wrong rounding mode!

---

### Flow 7 — Risk, Sanctions Screening & Beneficial Ownership
**Systems:** Risk/Sanctions Feed (`MockSanctionsFeed`) → Supplier MDM (`ApexERP`)

**Exact Sequence:**
1. **Screening Sources:** Maintain versioned list snapshots (`OFAC_SDN`, `EU_CONSOL`) refreshed every 7 days on the synthetic clock.
2. **Ownership Graph (Depth 2):** Supplier Legal Entity ← Parent Holding Co. (`60%–100%`) ← Ultimate Parent / UBO. Include at least one **minority-stake** link (`15%–25%`) so SCC must distinguish control from minor association (`R02`).
3. **Automated Screening Run (`screening_runs`) → Match (`screening_matches`):**
   - **True Positive (rare, ~1–2%):** High score (`0.94+`), matching registration/tax ID + address + parent link.
   - **Common-Name False Positive (~3–4%, `X10`):** Medium score (`0.72–0.82`), name-only similarity, different country/tax ID.
4. **Mandatory Human Review (`screening_reviews`):** Never auto-declare guilt! Status moves `pending_review` → `cleared_false_positive` OR `confirmed_match` (with analyst rationale & timestamp).
5. **Exposure Graph (`risk_exposures`):** Link confirmed/pending matches to affected **contracts, sites, open POs, unpaid invoices, and scheduled payments** so procurement can quantify exposure in reporting currency.

---

### Flow 8 — Communications & Evidence Documents (Emails & PDFs)
**Systems:** Email (`ApexMail`) → DMS (`ApexDMS`)

**Rules for Realistic Evidence:**
- Every `communication_messages` row must have **actual message content** (either a real `.eml`/`.txt` file at `body_ref` or structured text stored cleanly — **never blank `body_ref`**!).
- Create realistic **threads** around:
  - Price increase negotiation (*"Please accept +4% starting May 1"* — informal, unsigned!)
  - Credit memo request & follow-up reminders (`ENT` balance still unpaid)
  - Quality NCR notification & supplier 8D response
  - Delivery delay notice affecting 2 plants (`L02`)
  - Deviation/concession approval email (authorized exception!)
- **Fix Evidence PDFs (like `INV-2026-0720.pdf`):**
  - Fill **every** required business field: Seller name/address/Tax ID (GSTIN/EIN/VAT ID), Buyer Bill-To/Ship-To, Delivery/GRN Ref, Payment Terms, Invoice Due Date, Item/HS/Part Rev, Unit Price, Subtotal, **real statutory tax** (e.g., 18% GST CGST/SGST or IGST for India; VAT for DE; IVA for MX; exempt cert ref for US direct material), Grand Total, consistent comma formatting (`2,500,000.00`).
  - **Zero leaked database enums:** Display *"Unit Price"*, not `UNIT_PRICE`; *"Approved"*, not `draft_unsigned`.
  - Include real document format mix (`PDF`, `DOCX`, `EML`, `JSON`) matching config.

---

## 4. How the Triggering & Simulation Engine Should Actually Work

Replace your 6 hardcoded one-shot buttons with a **Clock-Driven, Parameterized, Idempotent Event Engine**:

### Design Rules
1. **Single Clock Rule:** Store `current_business_time` in a dedicated DB table (e.g., `platform.simulation_state`). **Every** generator run, event mutation, email timestamp, screening run, and overdue check reads this clock — **never** `datetime.now()`.
2. **Idempotency Key = `(event_type, target_entity_id, business_date, sequence_no)`** (or caller-supplied `idempotency_key`), **NOT** a global `event_key`! That way you can expire *Supplier A's cert* today and *Supplier B's cert* next month, while retrying the *same* call safely returns `skipped_idempotent`.
3. **Event Execution Creates Real Ripples (Not Isolated Row Edits):**
   - `EXECUTE_AMENDMENT(amendment_id)` → checks DoA → sets `executed`, `executed_at = business_time` → closes old `contract_pricing_terms` interval & inserts new one → creates new immutable DMS doc version (new bytes + hash!) → appends `contract_events` → optionally emails buyer/supplier.
   - `POST_GOODS_RECEIPT(po_line_id, qty, rejected_qty, quarantine_qty)` → enforces `received = accepted + rejected + quarantined` → updates PO status (`partially_received` / `received`) → if `rejected_qty > 0`, auto-opens `inspection` + `NCR` + `returns_and_rejections`.
   - `SUBMIT_INVOICE(po_id | grn_ids | service_entry_ids, price_mode, duplicate?)` → supports consolidated invoices, stale-price billing, overbilling, duplicate invoice numbers, tax calculation, and automatic 3-way match hold/dispute flagging.
   - `COMPLETE_PM_WORK_ORDER(wo_id, tasks_completed, attach_evidence, accept?)` → records task results → sets technical completion → conditionally creates `maintenance_acceptance` → optionally generates `service_entries` (never GRN!).
   - `ISSUE_WARRANTY_CLAIM(asset_or_lot, amount)` → creates claim → `replacement_requests` → `replacement_receipts` → free OR mistakenly billed replacement invoice.
   - `REPUBLISH_FX_RATE(provider, pair, fixing_date, new_rate)` → appends `version_no + 1` with `published_at = business_time` (never mutates prior versions).
   - `EXPIRE_SUPPLIER_CERT(cert_id)` → transitions cert to `expired` → logs `supplier_status_history` → leaves existing open POs exposed for SCC to detect.
   - `INGEST_SANCTIONS_MATCH(subject_id, source, match_type)` → runs screening → creates `match` + `pending_review` (human review required!).
   - `REPLACE_DMS_DOCUMENT(document_id, revision_note)` → **writes new real file bytes**, computes **new `sha256`**, inserts immutable `v(n+1)`, links via `document_relations(supersedes)`.
   - `ADVANCE_CLOCK_AND_TICK(new_business_time)` → advances `current_business_time` → automatically flips past-due `credit_entitlements` to `overdue`, past-due `supplier_certifications` to `expired`, and past-due `invoices` / `po_schedules` to overdue/late!
4. **Support Negative / Integration Chaos Events (for `X08`):**
   - Duplicate webhook delivery (same `idempotency_key` → no duplicate business effect)
   - Late-arriving event (e.g., GRN dated 10 days earlier arrives after invoice)
   - Re-playable audit event stream (`GET /api/v1/changes?cursor=...`)

---

## 5. Practical Target Scale for `dev_balanced` (Sweet Spot)

Don't jump straight to `v4_full_scale` until `dev_balanced` actually feels like a real mini-enterprise (~50–120 MB DB + real files on disk):

| Entity | Current (Broken) | Recommended `dev_balanced` Target |
|---|---:|---:|
| Active Buyer Sites (`US/MX/DE/JP/IN`) | 15 (empty holidays) | 15 (**with real country holidays & plant shifts**) |
| Suppliers / Hierarchy | 50 (0 parents, 0 suspended) | 50 (**~10 parent-subsidiary links, 2–3 suspended/probation**) |
| Contracts with PO/Service Activity | 47 / 173 (27%) | **120–150 / 173 (all 7 families active!)** |
| Purchase Orders | 47 (1 line each) | **250–400 (1–4 lines each, ~25% split deliveries)** |
| Goods Receipts (physical only) | 47 | **220–350 (goods lines only; ~10% short, ~12% late)** |
| Service Entries (services/maint/logistics) | 1 | **80–120 (real non-goods acceptance)** |
| Invoices | 47 (1:1 w/ PO) | **300–450 (incl. consolidated, holds, disputes, duplicates, stale prices)** |
| Assets / PM Plans / Work Orders | 1 / 1 / 1 | **30–40 assets / 40–60 PM plans / 120–200 WOs** |
| Inspections / NCRs / CAPAs / Warranty | 1 / 1 / 1 / 1 | **150+ inspections / 15–25 NCRs / 12–18 CAPAs / 10–15 warranty claims** |
| Credit Entitlements | 1 ($83 JPY) | **15–25 (realistic $5K–$150K eq., partial apps & overdue)** |
| FX Rate Rows (2 yrs, 2 distinct providers) | 10 (1 date, identical) | **200–500 (monthly `AVG_MONTHLY` + weekly/daily `SPOT`, distinct spreads)** |
| Tariff Measures | 1 | **20+ (`USMCA`, `MFN`, `SECTION_301`, effective dates)** |
| Email Threads / Messages (with real bodies) | 1 (blank `body_ref`) | **40–60 threads / 100–180 messages with real bodies** |
| Generated Documents (real files on disk) | 121 (all `404`, `.docx` only) | **120+ real files (`PDF`, `DOCX`, `EML`, `JSON`) matching SHA-256** |

---

## 6. Clean Implementation Order (Manager's Recommended Phasing)

Follow this exact order so you always have a working, verifiable vertical slice — don't try to boil the ocean at once:

### Phase A — Stop the Bleeding (Trust & Security)
1. Fix document persistence (`v4/current_run/documents/` written inside mounted volume; eliminate `404`s; real SHA-256 verification).
2. Add non-superuser, non-`BYPASSRLS` runtime DB role and verify fake-tenant isolation returns `0` rows.
3. Add `SOURCE_API_KEY` (read-only) vs `ADMIN_API_KEY` (mutations/events/generation) enforcement.
4. Remove leaked scenario IDs (`S07`, `G02`, `A01`, etc.) from business keys; move scenario expectations to an isolated fixture JSON.

### Phase B — Wire the Real Factory (Generator + Clock)
5. Add `platform.simulation_state` (`current_business_time`) and wire **all** generators & triggers to it.
6. Wire every unused config key in `backend/app/v4/generator/` and split `goods_receipts` (physical) from `service_entries` (maintenance, logistics, IT, SOW, CapEx).
7. Populate `source_record_key` on **100%** of transactional records (`contracts`, `POs`, `GRNs`, `invoices`, `work_orders`, `service_entries`).
8. Scale operational domains (`maintenance`, `quality`, `trade`, `risk`, `communication` with bodies) to the `dev_balanced` targets above, FX-scale rebates & credits, fix FX provider feeds (2 years, `SPOT` + `AVG_MONTHLY`, distinct rates), populate country holiday calendars, DoA tiers, PO schedules, UOM conversions, PPAP statuses, and depth-2 UBO links.
9. Fix US direct-material tax exemption rule + document clause diversification/language alignment + `INV-2026-0720.pdf`-style blank-field/enum/tax cleanup.

### Phase C — Upgrade the Event Engine & Source APIs
10. Convert `events.py` into parameterized, repeatable, idempotent business events + `ADVANCE_CLOCK_AND_TICK` + real-byte DMS replacement + shop-floor/commercial triggers.
11. Expose clean, **typed, read-only v4 source-system APIs** (paginated, filterable, cursor-based `/changes`), and isolate/archive legacy dual-generation endpoints.

### Phase D — Prove It & Tell the Truth
12. Add automated **Config-to-DB Integrity Tests** (assert DB actually matches preset ratios, non-zero files on disk matching SHA-256, zero leaked scenario IDs, zero `BYPASSRLS` leaks, zero blank `source_record_key`s, zero `service` contracts in `goods_receipts`).
13. Test determinism (same seed twice), safe reset (DB + disk), duplicate/late replay, and `v4_full_scale` benchmark in a disposable DB.
14. Update `README.md` so every single claim matches verified, tested reality.

---

## 7. Manager's Re-Audit Exit Checklist

Bring this back for Round 2 sign-off **only when every box is green:**
- [ ] Random document download from live API returns `200 OK` and bytes match DB `sha256`
- [ ] Fake `app.current_tenant_id` returns `0` rows under runtime DB role
- [ ] Unauthenticated call to `/api/v1/v4/events` or `/api/v1/admin/*` returns `401/403`
- [ ] `grep`/SQL scan finds **0** scenario IDs (`C01`, `S07`, `G02`, `A01`, etc.) in live business keys
- [ ] Zero `maintenance`/`logistics`/`it_saas`/`msa_sow` contracts routed through `goods_receipts`
- [ ] Zero blank `source_record_key` rows across contracts, POs, GRNs, service entries, invoices, and work orders
- [ ] `maintenance`, `quality`, `trade`, `risk`, and `communication` reflect realistic operational counts (no 1-row shells)
- [ ] Config ratios (split deliveries, multi-line POs, stale prices, overbilled qty, tariffs, revoked certs) actually match generated DB within tolerance
- [ ] Rebates & credit entitlements are FX-scaled to realistic automotive values; FX feeds span 2 years with distinct `ECB_REF` vs `FED_H10` rates and `AVG_MONTHLY`
- [ ] Site calendars contain real country holidays (`US`, `MX`, `DE`, `JP`, `IN`)
- [ ] Event triggers run multiple times for different targets, stamp synthetic `business_time` (never wall-clock), and create new file bytes/hashes on DMS replacement
- [ ] Clean typed read-only v4 source APIs exist and `README.md` matches actual tested behaviour
