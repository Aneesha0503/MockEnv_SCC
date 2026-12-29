# Stage 02 Completion Report — Quality/Replacement & Simulated Supplier Email

**Status:** VERIFIED (PASS — all Stage 02 acceptance gates and Stage 01 regression tests executed and passing)  
**Date:** 2026-12-21  
**Implemented Stage:** 2 (uses existing `001_core` + `002_goods` schema; no new Alembic migration)  
**Alembic Head Revision:** `002_goods`

---

## 1. Documentation Housekeeping Completed
- Updated root `AGENTS.md` and `README.md` to explicitly designate `scc-handoff/` as the authoritative implementation baseline.
- Prepended a concise **Superseded Historical Reference** banner to the 7 earlier Phase 01 markdown docs under `docs/` (`ARCHITECTURE.md`, `DATA_MODEL.md`, `ENTITY_RELATIONSHIPS.md`, `BUSINESS_WORKFLOWS.md`, `SYNTHETIC_DATA_GENERATION_DESIGN.md`, `SCENARIO_CATALOG.md`, `IMPLEMENTATION_PLAN.md`) without deleting any original content. Left `DATA_DICTIONARY.csv` untouched.

---

## 2. Scope Implemented vs Deferred

### Completed (Stage 02)
- Stage 02 fixture seeding in `backend/app/generation.py`: `CON-002`, `CV-003`, `PO-1002`, `PO-1002-1`, `GR-1002`, `QI-GR-1002` (`950` accepted / `50` rejected), `RR-1002` (notice `2026-12-16`, due `2026-12-26`, requested `50`), 4 additional deterministic PDFs (`DOC-CV-003`, `DOC-PO-1002`, `DOC-QI-GR-1002`, `DOC-RR-1002`), and 2 additional templates (`replacement_notice`, `invoice_email`).
- Persistent event runner & synthetic clock (`backend/app/events.py`):
  - Schedules `invoice-1002` (`CREATE_INVOICE`, `2026-12-20T09:00:00Z`), `replacement-20` (`ACCEPT_REPLACEMENT`, `2026-12-20T12:00:00Z`), and `replacement-30` (`ACCEPT_REPLACEMENT`, `2026-12-29T09:00:00Z`) as `PENDING`.
  - `CREATE_INVOICE`: renders `DOC-INV-1002` PDF first, persists `INV-1002` (`2500000.00` INR, `EMAIL`), and evaluates the active config's `invoice-email` rule to enqueue `email-inv-1002` at `+10` simulated minutes.
  - `GENERATE_INVOICE_EMAIL`: verifies stored invoice PDF SHA-256, renders deterministic RFC 5322 `.eml` (`render_email` in `backend/app/documents.py`) with exact PDF attachment bytes and stable boundary (no SMTP), stores `DOC-EML-INV-1002`, `EML-INV-1002`, `dms.email_attachments`, and `dms.document_links`.
  - `ACCEPT_REPLACEMENT`: enforces no overfill against `RR-1002.requested_quantity`, creates receipt + fully accepted inspection + `qms.replacement_receipts` link + inspection PDF, preserves original `due_on` (`2026-12-26`), and creates no extra invoice.
  - Monotonic clock advancement (`POST /api/v1/admin/clock/advance`), chronological ordering with dynamic re-query for enqueued events, `PAUSED`/`READY` controls (`POST /pause`, `POST /resume`), due-time guard (`409 EVENT_NOT_DUE`), epoch guard (`409 STALE_EPOCH`), idempotent replay, and SAVEPOINT rollback with `FAILED` attempt/error tracking and staged-file cleanup.
- Admin APIs (`backend/app/api/admin.py`): `GET /events` (status filter + read-only `event_rules`), `POST /events/{key}/execute`, `POST /clock/advance`, `POST /pause`, `POST /resume`.
- Integrity check (`backend/app/validation.py`): added `EMAIL` target verification to `document_link_targets_exist`.
- Frontend UI updates:
  - Activated **Events & Triggers** (`frontend/src/pages/EventsPage.tsx`) with synthetic clock, quick Stage 02 checkpoint buttons, pause/resume, status filters, execute/replay buttons, payload modal, and read-only `invoice-email` rule preset.
  - Updated **Overview** (`OverviewPage.tsx`) with **Initialize Stage 02**, **Pause/Resume Clock**, and **Open Events**.
  - Updated **Explorer** (`ExplorerPage.tsx`) with `EMAIL` target links and direct **Download EML** button on `dms/emails` rows.
  - Updated `Layout.tsx`, `types.ts`, `api/client.ts`, `App.tsx`, `compose.yaml`, and `settings.py` (`IMPLEMENTED_STAGE=2`, version `0.2.0`).

### Deferred (Not Started — Requires User Authorization)
- **Stage 03:** Services vertical (`003_services.sql`, EAM/WFM/SES).
- **Stage 04:** Rebate and financial recovery (`004_recovery.sql`).
- **Stage 05:** Editable versioned configs, `CUSTOM_GOODS` generator, editable templates, full incremental cursor hardening.
- **Stage 06:** Optional availability/warranty (`005_optional.sql`), extra scenarios, background volume.

---

## 3. Exact Verification Commands & Results

| Check | Command | Result |
|---|---|---|
| Docker Compose rebuild & start | `docker compose up --build -d` | PASS (`db`, `backend`, `frontend` built and healthy; `tsc --noEmit && vite build` passed) |
| Pytest suite (Stage 01 regression + Stage 02 acceptance & rollback on real PostgreSQL 17 `scc_mock_test`) | `backend\.venv\Scripts\pytest.exe backend -c backend/pytest.ini -v` | PASS (`12 passed, 1 warning in 11.03s`) |
| Live Stage 01 regression smoke | `backend\.venv\Scripts\python.exe scc-handoff/verification/smoke_live.py --stage 1 --reset` | PASS |
| Live Stage 02 smoke | `backend\.venv\Scripts\python.exe scc-handoff/verification/smoke_live.py --stage 2 --reset` | PASS (`invoice-1002`, EML attachment, `replacement-20`, late `replacement-30`) |
| Headless Chrome UI smoke | Playwright against `http://127.0.0.1:5173` | PASS (`CONSOLE_ERRORS=[]`, `PAGE_ERRORS=[]`) |

### Stage 02 Scenario Assertions Verified
- `QI-GR-1002` accepted `950`, rejected `50`, `RR-1002.due_on == 2026-12-26` → test-only oracle `125000.00`.
- `invoice-1002` executed at `2026-12-20T09:00:00Z` → `INV-1002` (`2500000.00`, `EMAIL`) + `DOC-INV-1002` PDF + enqueued `email-inv-1002` at `2026-12-20T09:10:00Z`.
- Clock advance to `2026-12-20T09:10:00Z` → exactly 1 EML (`EML-INV-1002`), parsed attachment bytes and SHA-256 **identical** to `DOC-INV-1002.pdf`.
- Duplicate execute of `invoice-1002` → `idempotent_replay: true`, still 1 EML and 2 invoices.
- Clock advance to `2026-12-20T12:00:00Z` → `GR-1003`/`QI-GR-1003` (`20` accepted) → total `970`, oracle `75000.00`.
- Clock advance to `2026-12-27T09:00:00Z` → past `2026-12-26` due date, `30` still outstanding.
- Clock advance to `2026-12-29T09:00:00Z` → `GR-1004`/`QI-GR-1004` (`30` accepted) → total `1000`, oracle `0.00`, late date preserved (`2026-12-29 > 2026-12-26`), no extra invoice.
- Overfill replacement event rejected (`422 REPLACEMENT_OVERFILL`), rolled back cleanly (zero DB/PDF artifacts), event recorded `FAILED` with `attempts=1` and `last_error`.
- `scc-handoff/verification/invariants.sql` returned 0 violations; `/api/v1/admin/validation` returned `11 passed, 0 failed`.

---

## 4. UI Screenshots
Saved under `docs/progress/screenshots/stage02/`:
- `01_overview_stage02.png`
- `02_events_initial.png`
- `03_events_completed.png`
- `04_explorer_emails.png`
- `05_explorer_replacements.png`

---

## 5. Known Limitations & Next Step
- `CON-002` title in the immutable `scc-handoff/fixtures/source_rows.json` contains a literal UTF-8 mojibake sequence (`â€"`), preserved verbatim because `scc-handoff/` is immutable.
- Event rule editing (`delay_minutes`, `enabled`) remains read-only until Stage 05.
- Ready for **"Implement Stage 03"** (services vertical) when instructed. Stopped after Stage 02.
