# Stage 01 Completion Report — Running Goods Walking Skeleton

**Status:** VERIFIED (PASS — all Stage 01 gates executed and passing on real PostgreSQL 17, Docker Compose, and headless Chrome)  
**Date:** 2026-12-20  
**Implemented Stage:** 1 (`001_core` + `002_goods`)  
**Alembic Head Revision:** `002_goods`

---

## 1. Scope Implemented vs Deferred

### Completed (Stage 01)
- Runnable Docker Compose stack (`compose.yaml`) with PostgreSQL 17 (`db`), FastAPI (`backend`), and Nginx-served React/TypeScript/Vite SPA (`frontend`), all bound strictly to loopback `127.0.0.1`.
- Safe `.env.example` and strict runtime settings validation (`MOCK_DB_NAME` guard forbidding production/system DBs, distinct non-empty `SOURCE_API_KEY` and `ADMIN_API_KEY`, non-wildcard CORS, safe `STORAGE_ROOT`).
- Alembic migrations wrapping `scc-handoff/schema/001_core.sql` and `002_goods.sql` statement-by-statement (`001_core` -> `002_goods`), plus named foreign-key and date-filter indexes per `scc-handoff/schema/README.md`. Exactly 27 Stage 01 tables created across the 8 mock schemas (`reference`, `erp`, `clm`, `qms`, `eam`, `wfm`, `dms`, `control`).
- Domain-validated Stage 01 fixture loader (`backend/app/generation.py`) loading canonical rows through stage 1 with `Decimal` arithmetic (`ROUND_HALF_UP` to `0.01`), FK/context checks, authoritative `control.contract_facts` hash verification, deterministic ReportLab PDF rendering (`invariant=1`), atomic staged writes (`mkstemp` + `fsync` + `os.replace`), `dms.documents` + `dms.document_links`, and `control.source_changes` ledger entries inside a single advisory-locked transaction (`pg_advisory_xact_lock`).
- Atomic rollback & epoch directory cleanup on initialization failure (verified live during remediation).
- Read-only source-system REST API (`/api/v1/{prefix}/{resource}`, `/api/v1/{prefix}/{resource}/{id}`, `/api/v1/dms/documents/{id}/download`, `/api/v1/changes`) with fixed route-to-model registry, `supplier_id`/`plant_id`/`from_date`/`to_date`/`updated_since` filtering (`422` for unsupported filters), pagination, SHA-256 download verification, and strict exclusion of `control/*` (`404`).
- Admin control API (`/api/v1/admin/*`) behind `ADMIN_API_KEY` (`SOURCE_API_KEY` returns `403`): `status`, `config`, `config/validate`, `initialize`, guarded `reset`, `runs`, `templates`, `templates/preview` (non-persistent PDF bytes), `validation`.
- React/TypeScript/Vite Control Center UI with in-memory-only admin bearer token auth gate (zero `localStorage`/`sessionStorage` usage) and 5 views:
  1. **Overview** (status, epoch, synthetic UTC clock, live DB counts, Initialize Stage 01, guarded Reset modal requiring `"RESET KAW MOCK"`, Run Integrity Check, Run History).
  2. **Enterprise Configuration** (read-only canonical preset display + live server-side draft validation via `POST /api/v1/admin/config/validate`).
  3. **Document Templates** (5 Stage 01 templates, placeholder chips, live non-persistent PDF preview & download).
  4. **Events & Triggers** (honestly marked unavailable until Stage 02).
  5. **Enterprise Explorer** (Reference, CLM, ERP, QMS, DMS tabs; EAM/WFM marked Stage 03; clickable cross-system FK links; linked DMS document lookup; SHA-256 verified inline PDF viewer/download; zero SCC findings or oracle values).
- Root `README.md`, `.gitignore`, and executable pytest suite (`backend/tests/`).

### Deferred (Not Started — Requires User Authorization)
- **Stage 02:** `INV-1002`, quality rejections/replacements (`RR-1002`), persistent event runner, synthetic clock advance, pause/resume, simulated EML mailbox (`dms.emails`).
- **Stage 03:** Services vertical (`003_services.sql`, EAM/WFM/SES).
- **Stage 04:** Rebate and financial recovery (`004_recovery.sql`).
- **Stage 05:** Editable versioned configs, `CUSTOM_GOODS` generator, editable templates, full incremental cursor hardening.
- **Stage 06:** Optional availability/warranty (`005_optional.sql`), extra scenarios, background volume.

---

## 2. Key Files Created

- Infrastructure & Docs: `compose.yaml`, `.env.example`, `.gitignore`, `README.md`, `docs/progress/STAGE_01.md`
- Backend:
  - `backend/Dockerfile`, `backend/requirements.txt`, `backend/alembic.ini`, `backend/pytest.ini`
  - `backend/migrations/env.py`, `script.py.mako`, `sql_loader.py`, `versions/001_core.py`, `versions/002_goods.py`
  - `backend/app/main.py`, `settings.py`, `errors.py`, `db.py`, `security.py`, `models.py`, `serializers.py`, `documents.py`, `validation.py`, `generation.py`, `services.py`
  - `backend/app/api/source.py`, `backend/app/api/admin.py`
  - `backend/tests/conftest.py`, `test_stage01_db_and_domain.py`, `test_stage01_api.py`
- Frontend:
  - `frontend/Dockerfile`, `nginx.conf`, `package.json`, `tsconfig.json`, `vite.config.ts`, `index.html`
  - `frontend/src/main.tsx`, `App.tsx`, `types.ts`, `index.css`, `vite-env.d.ts`, `api/client.ts`
  - `frontend/src/components/Layout.tsx`, `Modal.tsx`, `StatusBadge.tsx`
  - `frontend/src/pages/OverviewPage.tsx`, `ConfigPage.tsx`, `TemplatesPage.tsx`, `EventsPage.tsx`, `ExplorerPage.tsx`
- Note: `scc-handoff/` was kept completely unmodified as the immutable baseline.

---

## 3. Defects Found & Fixed During Verification

1. **Recipe-level `title` metadata in `document_recipes.json`:** `supply` and `amendment` recipes include a `title` key not declared as a `$placeholder` in the template, which initially caused `POST /api/v1/admin/initialize` to fail with `422 UNKNOWN_TEMPLATE_PARAMS` (and confirmed atomic DB rollback + zero orphan files in `storage/`). Fixed in `backend/app/generation.py` (filter only undeclared `title` recipe metadata for fixture rendering) and `backend/app/services.py` (`sample_params` exposes declared fields only), keeping `POST /api/v1/admin/templates/preview` strictly rejecting unknown params.
2. **FastAPI `Body(...)` on `POST /api/v1/admin/config/validate`:** Caught by headless Chrome UI smoke test — `body: Any` without `Body(...)` was interpreted as a required query parameter (`422`). Fixed in `backend/app/api/admin.py` and covered with a regression test in `backend/tests/test_stage01_api.py`.
3. **Factory startup entrypoint:** Removed unconditional module-level `app = create_app()` in `backend/app/main.py` and configured `uvicorn app.main:create_app --factory` in `backend/Dockerfile` so tests can import `app.main` cleanly while server startup still fails fast on missing/invalid settings.

---

## 4. Exact Verification Commands & Results

| Check | Command | Result |
|---|---|---|
| Package fixture check | `backend\.venv\Scripts\python.exe scc-handoff/verification/check_fixtures.py` | PASS (`canonical config schema`, 41 staged SQL tables, 386 rows, 55 doc recipes, 8 events) |
| Reference config check | `backend\.venv\Scripts\python.exe scc-handoff/verification/validate_config.py` | PASS (`valid: true`, `rejected_quantity: 50`) |
| Reference PDF render | `backend\.venv\Scripts\python.exe scc-handoff/verification/render_reference.py --out ./tmp/reference-pdfs` | PASS (`Rendered 55 fixture PDFs`) |
| Frontend TypeScript + Vite build | `npm run build` (in `frontend/`) | PASS (`tsc --noEmit && vite build`, 1.50s; Docker multi-stage build also PASS) |
| Docker Compose startup & Alembic migration | `docker compose up --build -d` | PASS (`db` healthy, `backend` migrated `001_core -> 002_goods` & healthy, `frontend` serving `127.0.0.1:5173`) |
| Pytest suite (real PostgreSQL 17 `scc_mock_test`) | `backend\.venv\Scripts\pytest.exe backend -c backend/pytest.ini -v` | PASS (`10 passed, 1 warning in 3.89s`) |
| Live Stage 01 API smoke | `backend\.venv\Scripts\python.exe scc-handoff/verification/smoke_live.py --stage 1 --reset` | PASS (`PASS Stage 01 source rows, auth, PDFs and initialization`) |
| Headless Chrome UI smoke | Playwright against `http://127.0.0.1:5173` (Chrome channel) | PASS (`CONSOLE_ERRORS=[]`, `PAGE_ERRORS=[]`, `localStorage.length=0`, `sessionStorage.length=0`) |

### Coverage Verified in Pytest
- Fresh empty DB upgrade (`downgrade base` -> `upgrade head`), exact 27 Stage 01 tables across 8 mock schemas, Stage 03/04 tables absent, revision `002_goods`.
- Settings guard rejecting identical `SOURCE_API_KEY == ADMIN_API_KEY` and forbidden DB names (`production`).
- PostgreSQL constraints rejecting missing FK, invalid item kind/UOM, non-INR currency, and mismatched `invoice_lines.line_total`.
- Auth separation (`401` missing/invalid, `403` source token on admin, `404` for `/api/v1/control/*` and unimplemented Stage 03/04 resources).
- Guarded reset rejecting bad confirmation (`422`) and stale epoch (`409`) without mutating DB.
- SQL invariants (`scc-handoff/verification/invariants.sql`) — 0 violations across all 7 queries; `/api/v1/admin/validation` — `11 passed, 0 failed`.
- Independent test-side G01 oracle check (`CV-002` effective `2026-12-01`, `PO-1001` citing stale `CV-001`, `INV-1001` total `2500000.00`, diff `100000.00` against `control.contract_facts` — never exposed on source APIs).
- Template preview returning real `%PDF` bytes with zero DB/disk persistence, rejecting missing/unknown params (`422`).
- All 5 Stage 01 PDFs byte-identical (identical SHA-256) across reset and re-initialization; disk corruption returns `500 DOCUMENT_CHECKSUM_MISMATCH`; traversal paths rejected.
- `GET /api/v1/changes` ordered sequence ledger and `409 RESET_REQUIRED` for old epoch cursor.

---

## 5. Dataset Counts (Stage 01 Live Run `RUN-E0004`, Epoch 4)

| Resource | Count |
|---|---:|
| `reference.plants` | 2 (`PL-01`, `PL-02`) |
| `reference.items` | 1 (`MAT-001`) |
| `erp.suppliers` | 1 (`SUP-001`) |
| `clm.contracts` | 1 (`CON-001`) |
| `clm.contract_versions` | 2 (`CV-001`, `CV-002`) |
| `erp.purchase_orders` | 1 (`PO-1001`) |
| `erp.po_lines` | 1 (`PO-1001-1`) |
| `erp.receipts` | 1 (`GR-1001`) |
| `qms.inspections` | 1 (`QI-GR-1001`) |
| `erp.invoices` | 1 (`INV-1001`, total `2500000.00` INR) |
| `erp.invoice_lines` | 1 (`INV-1001-1`) |
| `dms.documents` | 5 (`DOC-CV-001`, `DOC-CV-002`, `DOC-PO-1001`, `DOC-QI-GR-1001`, `DOC-INV-1001`) |
| `dms.document_links` | 6 |

---

## 6. Sample Live Source API Outputs

- `GET /api/v1/clm/contract-versions` -> `CV-001` (`SUPERSEDED`, `2026-01-01` to `2026-12-01`) and `CV-002` (`EXECUTED`, executed `2026-11-25`, effective `2026-12-01` to `2027-01-01`).
- `GET /api/v1/erp/purchase-orders` -> `PO-1001` (`supplier_id: "SUP-001"`, `plant_id: "PL-01"`, `cited_version_id: "CV-001"`, `ordered_on: "2026-12-03"`, `currency: "INR"`).
- `GET /api/v1/qms/inspections` -> `QI-GR-1001` (`receipt_id: "GR-1001"`, `inspected_quantity: "1000.0000"`, `accepted_quantity: "1000.0000"`, `rejected_quantity: "0.0000"`).
- `GET /api/v1/erp/invoices` -> `INV-1001` (`total: "2500000.00"`, `currency: "INR"`, `status: "APPROVED"`, `submission_channel: "PORTAL"`, `updated_at: "2026-12-20T09:00:00Z"`).
- `GET /api/v1/dms/documents/DOC-CV-002/download` -> real `%PDF` bytes (`2955` bytes, SHA-256 `cc0acc14198ca65fba49bcf06ac0d6c7d2ec62e28431e8723e7cda4d7fe6099e`).

---

## 7. UI Screenshots

Saved under `docs/progress/screenshots/`:
- `01_auth_gate.png` — Admin token sign-in screen (memory-only token).
- `02_overview_ready.png` — Overview after UI Initialize Stage 01 + Run Integrity Check (`11 passed, 0 failed`).
- `03_config.png` — Enterprise Configuration view with live server validation derived values.
- `04_templates_preview.png` — Document Templates view with amendment preview form and PDF iframe.
- `05_explorer_clm.png` — Enterprise Explorer CLM contract versions (`CV-001`, `CV-002`).
- `06_explorer_po_detail.png` — `PO-1001` detail modal with clickable FK links and linked DMS document.
- `07_explorer_pdf_modal.png` — DMS PDF viewer modal showing SHA-256 verification badge.

Generated `storage/epoch_4/DOC-CV-002.pdf` was also inspected directly and confirmed to display the revised INR 2400.00 price, prior INR 2500.00 price, executed/effective dates, and synthetic footer.

---

## 8. Known Limitations

- Headless Chrome's built-in PDF viewer plugin renders a dark box inside `<iframe src="blob:...">` during automated screenshots (works normally in interactive desktop Chrome/Edge; actual PDF bytes were verified directly and via `view_file`).
- Events & Triggers, synthetic clock advancement, replacement flows, and simulated EML mailbox are intentionally deferred to Stage 02.
- EAM/WFM (Stage 03), rebate/recovery (Stage 04), editable custom configs/templates (Stage 05), and supplemental scenarios/background volume (Stage 06) are not yet implemented.
- `local` PostgreSQL 18 on host port `5432` was left untouched; Docker Compose maps PostgreSQL 17 to `127.0.0.1:5433`.
- Minor deprecation warning from `starlette.testclient` / `anyio.abc.BlockingPortal` under `anyio-4.16.0` during pytest (harmless, upstream Starlette).

---

## 9. Next-Stage Prerequisites (Stage 02)

Stage 01 is ready for user sign-off. Do **not** begin Stage 02 automatically. When ready, instruct: **"Implement Stage 02"** to add `INV-1002`, quality rejections/replacements (`RR-1002`), persistent event execution, synthetic clock advancement, pause/resume, and the simulated EML mailbox on top of the existing `002_goods` schema.
