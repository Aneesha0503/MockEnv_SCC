# SCC v4 Mock Environment — Remaining Issues (Post Round-2 Audit)

- **Audit Date:** 2026-12-29
- **Status:** **CONDITIONAL HOLD** — Major Round-2 turnaround verified (~80% fixed for real). Clear these remaining items for final sign-off.
- **Explicit Exclusion:** `MOCK_AUTH_ENABLED=false` in the running container is intentionally excluded from this list per developer request (kept off for local debugging). *Remember to flip it to `true` before any shared/staging deployment.*

---

## 1. Regression / Data Integrity Bug (Must Fix)

### 1.1 Seven `-R` Invoices Have Zero Line Items (`inv_subtotal_vs_lines_broken = 7`)
- **Impact:** Passed cleanly (`0` errors) in Round 1, **regressed in Round 2**. All 7 invoices are `on_hold` headers with `lines = 0`, causing `subtotal_amount - SUM(invoice_lines.net_amount) = 100%` of the invoice.
- **Affected Rows:**
  | Invoice No | Currency | Subtotal Amount | Line Sum | Lines | Status |
  |---|---|---:|---:|---:|---|
  | `INV-IN-000089-R` | INR | `2,400,700.69` | `0.00` | `0` | `on_hold` |
  | `INV-MX-000134-R` | MXN | `203,990.50` | `0.00` | `0` | `on_hold` |
  | `INV-DE-000049-R` | EUR | `316,987.11` | `0.00` | `0` | `on_hold` |
  | `INV-JP-000169-R` | JPY | `5,689,649.90` | `0.00` | `0` | `on_hold` |
  | `INV-DE-000247-R` | **MXN** | `1,045,925.08` | `0.00` | `0` | `on_hold` |
  | `INV-MX-000176-R` | **JPY** | `78,929,126.07` | `0.00` | `0` | `on_hold` |
  | `INV-JP-000080-R` | JPY | `24,622,380.76` | `0.00` | `0` | `on_hold` |
- **Bonus Sanity Check:** Confirm whether `INV-DE-000247-R` billed in `MXN` and `INV-MX-000176-R` billed in `JPY` are intentional cross-border supplier currencies or mismatched numbering prefixes.
- **Done Criteria:** Every invoice (including `-R` replacement/duplicate/warranty invoices) has `invoice_lines` whose `SUM(net_amount)` equals `subtotal_amount` (`inv_subtotal_vs_lines_broken = 0`).

---

## 2. Operational Realism Gaps

### 2.1 Unrealistic AP Hold Rate (`41.5%` vs. `~6%` Target)
- **Evidence:** **`110` active `invoice_holds`** across **`265` invoices** (`41.5%`), heavily padded with `DOC_PENDING: Pending 3-way match verification`.
- **Why It Matters:** `dev_balanced.json` targets `invoice_hold_ratio: 0.06`. Having over 40% of invoices on hold does not resemble a functioning automotive AP department.
- **Done Criteria:** Bring active holds into a realistic band (roughly `6%–15%`), keeping `DOC_PENDING` / `PRICE_VAR` / `QTY_VAR` holds tied to genuinely mismatched or pending-receipt invoices.

### 2.2 Zero Quarantined Goods Receipt Lines (`quarantined_grn_lines = 0`)
- **Evidence:** Out of `291` GRNs, there are `18` rejected lines, **`0` quarantined lines**.
- **Why It Matters:** Incoming inspection in automotive manufacturing regularly holds suspect lots in quality quarantine (`quantity_quarantined > 0`) pending NCR/MRB disposition — distinct from immediate dock rejection.
- **Done Criteria:** Populate realistic quarantined quantities on a subset of inspected/NCR-linked GRN lines (maintaining `received = accepted + rejected + quarantined`).

### 2.3 Identical Mon–Fri Shift Pattern Across All 15 Site Calendars
- **Evidence:** All 15 `organisation.site_calendars` rows now have realistic country holidays (`12`–`14` each), **but all 15 still use identical `working_days = {1,2,3,4,5}`**.
- **Why It Matters:** Minor, but real automotive assembly plants often run Saturday shifts (`{1,2,3,4,5,6}`) or scheduled shutdowns while corporate offices run Mon–Fri.
- **Done Criteria:** Differentiate at least plant vs. corporate office calendars where relevant.

---

## 3. Document & Clause Quality Gaps

### 3.1 55 of 132 Documents (42%) Have Zero Extracted Clauses
- **Evidence:** `docs_without_clauses = 55` (up from `41` in Round 1).
- **Done Criteria:** Confirm which document types *intentionally* lack clauses (e.g., raw JSON feeds, standalone evidence files) and ensure every contract/amendment PDF/DOCX has corresponding `extracted_clauses` (or document this expectation explicitly).

### 3.2 Remaining Single-Template Boilerplate Clauses
- **Evidence** (`document.extracted_clauses`):
  - `CL-FX-01`: `56` rows — **`1` unique text**
  - `CL-QLT-01`: `43` rows — **`1` unique text**
  - `CL-SVC-01`: `34` rows — **`1` unique text**
  - `CL-TRD-01`: `19` rows — **`1` unique text**
  - `CL-WAR-01`: `43` rows — `3` unique texts
  - `CL-PRC-01`: `77` rows — `5` unique texts
  - *(Better already: `CL-PAY-01` has `31` unique texts; `CL-DEL-01` has `43` unique texts.)*
- **Done Criteria:** Vary wording/parameters across contract families, jurisdictions, and pricing/quality/SLA/tariff regimes (e.g., actual FX fixing timing, different warranty remedies, site-specific IATF/ISO scopes, domestic vs. USMCA vs. Section 301 trade terms).

### 3.3 Language Mismatch Between Document Metadata and Extracted Clauses
- **Evidence:** `document_assets` tags `90 / 132` documents as non-English (`de`: 27, `es`: 31, `hi`: 18, `ja`: 14; `en`: 42), while sampled `es` clauses (`CON-000002`, `CON-000004`) are **100% English**.
- **Done Criteria:** Either store localized/bilingual clause text matching `document_assets.language`, or honestly label English-text contracts as `en` (with `jurisdiction`/entity country handling regional identity).

---

## 4. API Hygiene & Database Role Verification

### 4.1 Legacy API Sprawl Grew (`54 → 74` Endpoints)
- **Evidence:** All legacy `/api/v1/admin/*` routes (`doc-maker`, `doc-library`, `lifecycles`, `synth`, `events`, `clock`, `/api/v1/changes`, `/api/v1/{prefix}/{resource}`) still sit live alongside `/api/v1/v4/*` and the 20 new `/api/v1/v4/source/*` routes.
- **Duplicate Route:** Both `/api/v1/v4/documents/{document_id}/download` and `/api/v1/v4/source/documents/{document_id}/download` exist side-by-side.
- **Done Criteria:** Isolate legacy routes behind a feature flag or separate dev-only router, and clearly deprecate/hide them from the v4 OpenAPI contract.

### 4.2 Confirm Backend Runtime Role Switching (`scc_mock` → `scc_app`)
- **Evidence:** All live idle connections in `pg_stat_activity` belong to `scc_mock` (`rolsuper = t`, `rolbypassrls = t`). `scc_app` itself **works properly** (verified: fake tenant returns `0` contracts and `0` suppliers).
- **Done Criteria:** Add/verify an automated API-level integration test confirming `/api/v1/v4/source/*` executes under `SET LOCAL ROLE scc_app` and returns `0` rows when given a foreign/fake `tenant_id` (zero fallback to `scc_mock`).

---

## 5. Minor Code & Schema Polish

### 5.1 Typo in `events.py` Catalog Description
- **Location:** [`backend/app/v4/events.py#L30`](file:///c:/Users/Ayub/Documents/SCC/MockEnv/backend/app/v4/events.py#L30)
- **Issue:** Description text spells **`AMMENDMENT_EXECUTED`** (double `M`). *(The actual `contract.contract_events` DB rows correctly use `AMENDMENT_EXECUTED`.)*

### 5.2 `v4_simulation_state` Placed in `public` Schema
- **Evidence:** `public.v4_simulation_state` sits outside the 13 canonical schemas (`platform`, etc.).
- **Done Criteria:** Minor architectural cleanup — either move to `platform.simulation_state` or explicitly document why it lives in `public`.

---

## 6. Still Unverified (Not Destructively Tested Against Live DB)

Run these against a **disposable test DB** (e.g., `scc_v4_test`) before final release sign-off:
- [ ] **Determinism:** Two clean runs with identical seed produce matching row counts, keys, prices, and document SHA-256 hashes.
- [ ] **Safe reset:** Reset wipes only the target mock DB and `storage/v4/current_run/` with zero orphan or missing files.
- [ ] **Duplicate / out-of-order / late event replay:** Retrying the same idempotency key produces `skipped_idempotent`; late GRN/invoice sequences do not corrupt balances.
- [ ] **`v4_full_scale` benchmark:** Verify generation time, DB/disk size, and `/api/v1/v4/source/changes` cursor pagination performance.
- [ ] **Interactive frontend click-through:** Verify every Control Center tab reflects v4 data cleanly without broken/stale legacy controls.
