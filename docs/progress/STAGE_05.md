# Stage 05 Completion Report — Config Editing, Reliable Integration & Hardening

**Status:** VERIFIED (PASS — all Stage 05 acceptance gates and Stage 01–04 regressions passed)  
**Date:** 2026-12-21  
**Implemented Stage:** 5  
**Alembic Head Revision:** `004_recovery` (39 tables across 8 mock schemas; no new migration required)

---

## 1. Scope Implemented vs Deferred

### Completed (Stage 05)
- **Versioned Configuration API** (`backend/app/services.py`, `backend/app/api/admin.py`):
  - `GET /api/v1/admin/configs` lists immutable saved revisions (`CANONICAL` and `CUSTOM_GOODS`).
  - `POST /api/v1/admin/configs` validates schema + cross-field rules (`422` on invalid draft, zero DB write), enforces optimistic locking (`409 STALE_REVISION`), and persists a new immutable `control.config_versions` row (`CFG-R<n>`). Never mutates existing source records or pending events.
- **Bounded `CUSTOM_GOODS` Scenario Generator** (`backend/app/custom_goods.py`):
  - Dispatched from `initialize_environment` when initializing with a `CUSTOM_GOODS` config revision.
  - Generates isolated `CUS-E<epoch>-*` identifiers (never colliding with canonical fixtures; no oracle).
  - Persists `control.contract_facts` and renders contract/PO/inspection/replacement/invoice PDFs from persisted facts, schedules `GENERATE_INVOICE_EMAIL` when `email_enabled=true`, and passes all integrity checks.
- **Protected Template Revision Saving** (`POST /api/v1/admin/templates`):
  - Validates `string.Template` syntax, rejects missing protected required placeholders (`422 MISSING_REQUIRED_PLACEHOLDERS`), rejects unknown placeholders (`422 UNKNOWN_PLACEHOLDERS`), enforces optimistic locking (`409 STALE_TEMPLATE_VERSION`), persists immutable `control.template_versions` rows, and never rewrites historical rendered PDFs.
  - `GET /api/v1/admin/templates` and `POST /api/v1/admin/templates/preview` resolve latest persisted versions.
- **Incremental Cursor Hardening** (`GET /api/v1/changes`):
  - Ordered committed sequence ledger, pagination (`limit`/`has_more`/`next_cursor`), `422 INVALID_CURSOR`, and `409 RESET_REQUIRED` for old epoch cursors after reset/reinitialize.
- **Frontend UI**:
  - `ConfigPage.tsx`: Canonical vs **Custom Goods** tabs, live derived quantities, server validation, **Save New Revision**, and immutable revision history table.
  - `TemplatesPage.tsx`: editable template content textarea, protected placeholder badges, **Save New Version**, and live PDF preview.
  - `OverviewPage.tsx`: configuration revision selector dropdown for **Initialize**; updated labels and `Layout.tsx` footer to Stage 05.

### Deferred (Optional — Requires User Authorization)
- **Stage 06:** Optional `005_optional.sql` (availability/warranty), supplemental scenarios (`G04/G05`, `S03/S04`, `R02`), and configurable background volume generation.

---

## 2. Exact Verification Commands & Results

| Check | Command | Result |
|---|---|---|
| Docker Compose rebuild & start | `docker compose up --build -d` | PASS (`db`, `backend`, `frontend` built and healthy; `tsc --noEmit && vite build` clean) |
| Pytest suite (real PostgreSQL 17 `scc_mock_test`, Stages 01–05) | `backend\.venv\Scripts\pytest.exe backend -c backend/pytest.ini -v` | PASS (`18 passed, 1 warning in 34.78s`) |
| Live Stage 05 smoke (includes cursor ordering & reset `409`) | `backend\.venv\Scripts\python.exe scc-handoff/verification/smoke_live.py --stage 5 --reset` | PASS (Stages 01–05 + change cursor & reset) |
| Headless Chrome UI smoke | Playwright against `http://127.0.0.1:5173` | PASS (`CONSOLE_ERRORS=[]`, `PAGE_ERRORS=[]`) |

### Stage 05 Acceptance Assertions Verified
- Invalid `CUSTOM_GOODS` draft (`accepted_quantity > quantity`) rejected (`422`) with zero DB write; stale `expected_revision` rejected (`409`).
- Saved `CUSTOM_GOODS` revision initialized into isolated `CUS-E<epoch>-*` records with derived `rejected_quantity=20` and `invoice_total=230000.00`, email event fired at `+15m`, and all validation checks passed.
- Template save rejected missing protected placeholders (`422 MISSING_REQUIRED_PLACEHOLDERS`) and unknown placeholders (`422 UNKNOWN_PLACEHOLDERS`); valid v2 revision previewed as `%PDF` while historical `DOC-INV-1001.pdf` SHA-256 stayed identical byte-for-byte.
- Incremental `/api/v1/changes` pagination returned strictly sorted unique sequences, rejected malformed cursor (`422`), and returned `409 RESET_REQUIRED` for pre-reset cursor in `smoke_live.py --stage 5 --reset`.

---

## 3. UI Screenshots
Saved under `docs/progress/screenshots/stage05/`:
- `01_overview_stage05.png`
- `02_config_custom_goods.png`
- `03_templates_editor.png`

---

## 4. Next Step
Stopped after Stage 05. Ready for optional **"Implement Stage 06"** (supplemental scenarios and background volume) when instructed.
