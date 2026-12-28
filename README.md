# Kaveri Auto Works — SCC Mock Manufacturing Enterprise Environment

Independent, synthetic manufacturing enterprise environment providing mock source-system evidence and control tooling for the Supplier Contract Control (SCC) platform.

> **Authoritative baseline:** [`scc-handoff/`](scc-handoff/README_FIRST.md) governs the schema, fixtures, templates, API contracts, and staged roadmap. Earlier Phase 01 design documents under `docs/` are preserved as superseded historical references.
>
> **Current implemented baseline:** **Stage 05** (Stages 01–04 core verticals + versioned config editing, `CUSTOM_GOODS` generator, template revisions, and incremental cursor hardening). Fictional enterprise **Kaveri Auto Works** (`KAW`), INR pre-tax only. No SCC compliance verification, findings, or obligation extraction is implemented here.

## Quick Start (Docker Compose)

1. Copy `.env.example` to `.env` and set **two distinct** random values for `SOURCE_API_KEY` and `ADMIN_API_KEY`, plus a local `MOCK_DB_PASSWORD`:
   ```powershell
   Copy-Item .env.example .env
   ```
   If local PostgreSQL already occupies port `5432`, set `MOCK_DB_HOST_PORT=5433` in `.env`.

2. Start PostgreSQL, backend (runs Alembic `001_core` + `002_goods`), and frontend:
   ```powershell
   docker compose up --build -d
   ```

3. Open the Control Center UI:
   - **UI:** `http://127.0.0.1:5173`
   - **Backend API:** `http://127.0.0.1:8080`
   - **Health check:** `http://127.0.0.1:8080/healthz`
   - **OpenAPI docs:** `http://127.0.0.1:8080/docs`

4. Unlock the UI by pasting your `ADMIN_API_KEY` (stored strictly in browser memory — never persisted to local storage).

5. Click **Initialize Stage 01** on the Overview page to populate the canonical goods scenario (`SUP-001`, `CON-001`, `CV-001`, `CV-002`, `PO-1001`, `GR-1001`, `QI-GR-1001`, `INV-1001`, and 5 deterministic PDFs).

## Verification Commands

### Reference package checks
```powershell
python scc-handoff/verification/check_fixtures.py
python scc-handoff/verification/validate_config.py
python scc-handoff/verification/render_reference.py --out ./tmp/reference-pdfs
```

### Backend pytest suite (requires disposable PostgreSQL)
```powershell
cd backend
$env:TEST_MOCK_DB_URL="postgresql+psycopg://scc_mock:<password>@127.0.0.1:5432/scc_mock"
$env:TEST_MOCK_DB_NAME="scc_mock"
pytest -v
```

### Live smoke test (disposable mock environment only)
```powershell
$env:SOURCE_API_KEY="<your-source-key>"
$env:ADMIN_API_KEY="<your-admin-key>"
python scc-handoff/verification/smoke_live.py --stage 5 --reset
```

### Frontend build
```powershell
cd frontend
npm install
npm run build
```

## Reset Safety

- Destructive reset (`POST /api/v1/admin/reset`) requires:
  - `ADMIN_API_KEY` bearer token (`SOURCE_API_KEY` receives `403`).
  - Matching `expected_epoch`.
  - Exact confirmation string `"RESET KAW MOCK"`.
  - Connected `current_database()` strictly matching `MOCK_DB_NAME` (forbidden DB names such as `postgres`, `prod`, `production` are always rejected).
- Only files under `STORAGE_ROOT/epoch_<N>/` are removed during reset.
- Never point `MOCK_DB_URL` at any non-mock database.

## Stage Boundaries

- **Implemented:** Stage 01 (`001_core` + `002_goods`), Stage 02 (quality/replacements, events, clock, EML mailbox), Stage 03 (`003_services`, EAM/WFM/SES), Stage 04 (`004_recovery`, claims/settlements/credits/applications), and Stage 05 (config versioning, `CUSTOM_GOODS` generator, protected template revisions, incremental cursor hardening).
- **Deferred (optional):** Stage 06 (`005_optional.sql`, supplemental scenarios `G04/G05`, `S03/S04`, `R02`, background volume).
