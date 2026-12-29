# SCC v4 — Mock Multinational Automotive Enterprise Environment

Independent, deterministic, multi-currency mock manufacturing enterprise environment aligned with the **SCC Canonical Data Schema v4.0** (`v4- final/`).

## Quick Start (Docker Compose)
1. Copy `.env.example` to `.env` and set `MOCK_DB_PASSWORD`, `V4_APP_DB_PASSWORD`, `SOURCE_API_KEY`, and `ADMIN_API_KEY`:
   ```powershell
   Copy-Item .env.example .env
   ```
   - **`MOCK_AUTH_ENABLED=true` (default):** Enforces distinct Bearer tokens (`SOURCE_API_KEY` for read-only `/api/v1/v4/source/*`, `ADMIN_API_KEY` for `/api/v1/v4/*` & `/api/v1/admin/*` control/mutation endpoints).
   - Set `MOCK_AUTH_ENABLED=false` in `.env` **only** if you want tokenless local UI browsing on `http://127.0.0.1:5173`.

2. Start PostgreSQL 17, backend, and frontend:
   ```powershell
   docker compose up --build -d
   ```

3. Endpoints & UI:
   - **Control Center:** `http://127.0.0.1:5173`
   - **Interactive v4 SVG ERD:** `http://127.0.0.1:5173/v4-erd.html`
   - **Backend OpenAPI docs:** `http://127.0.0.1:8080/docs`
   - **Health check:** `http://127.0.0.1:8080/healthz`

## Architecture Summary
- **13 Source-Side Enterprise Schemas · 149 Canonical Tables** (`scc_v4_mock`): `platform`, `organisation`, `commercial`, `supplier`, `document`, `contract`, `procurement`, `quality`, `maintenance`, `finance` (incl. multi-currency FX), `trade` (HS/tariffs/origin), `risk` (sanctions screening & depth-2 beneficial ownership), and `communication`.
- **Single Authoritative Synthetic Clock:** `public.v4_simulation_state` (`current_business_time`, RLS-protected). Generators, event mutations, and clock-tick transitions never stamp host `datetime.now()`.
- **Database Security & RLS:** `147/149` canonical tables enforce `ENABLE` + `FORCE ROW LEVEL SECURITY`. All typed read-only source APIs execute under the non-superuser, `NOBYPASSRLS`, `SELECT`-only role **`scc_app`**. Owner role (`scc_mock`) is used exclusively for migrations, resets, generation, and event execution.
- **SCC-owned schemas intentionally excluded** (`integration`, `mapping`, `obligation`, `evidence`, `assurance`, `monitoring`, `configuration`, `analytics`).
- **Strict Goods vs. Service Separation:** Physical goods (`master_supply`, `framework`) flow through `procurement.goods_receipts`; non-goods (`maintenance`, `logistics`, `it_saas`, `msa_sow`, `construction_capex`) flow exclusively through `procurement.service_entries`.
- **Realistic Multi-Format Documents:** Real `.pdf`, `.docx`, `.eml`, and `.json` files stored under `./storage/v4/current_run/` with verified SHA-256 digests, bilingual executive headers for non-English jurisdictions, US industrial tax exemption certificates, and genuine new-byte DMS replacements.
- **Isolated Golden Scenario Manifest:** Zero scenario IDs (`S07`, `G02`, `A01`, etc.) in live enterprise business keys; expectations reside strictly in `storage/v4/isolated_fixtures/expected_outcomes.json` (never exposed via source APIs).
- **14-section Multinational Configuration Catalog:** Presets `dev_balanced` (default, `< 200 MB`, replaces previous run), `smoke_mini`, and `v4_full_scale`.
- **Parameterized, Repeatable, Idempotent Event Engine:** 10 triggers (`EXECUTE_AMENDMENT`, `POST_GOODS_RECEIPT`, `SUBMIT_INVOICE`, `COMPLETE_PM_WORK_ORDER`, `ISSUE_WARRANTY_CLAIM`, `REPUBLISH_FX_RATE`, `EXPIRE_SUPPLIER_CERT`, `INGEST_SANCTIONS_MATCH`, `REPLACE_DMS_DOCUMENT`, `MARK_CREDIT_OVERDUE`) + `POST /api/v1/v4/clock/advance` with automatic past-due cert/credit transitions.

## Typed Read-Only v4 Source APIs (`/api/v1/v4/source/*`)
Authenticated via `SOURCE_API_KEY`, backed by read-only `NOBYPASSRLS` role `scc_app`:
- `/suppliers`, `/suppliers/{id}`
- `/contracts`, `/contracts/{id}`
- `/purchase-orders`, `/purchase-orders/{id}`
- `/goods-receipts`, `/service-entries`
- `/invoices`, `/invoices/{id}`, `/credit-entitlements`, `/fx-rates`
- `/work-orders`, `/inspections`, `/tariff-measures`, `/screening-matches`, `/messages`
- `/documents`, `/documents/{id}/download` (with `X-Content-SHA256`)
- `/changes?cursor=...&limit=...` (replayable incremental change stream)

## Key Paths
- `backend/migrations_v4/sql/` — v4 physical PostgreSQL DDL (`000_bootstrap.sql` – `007_runtime_role_and_sim_state.sql`)
- `backend/app/v4/` — config schema, presets, validator, generator (`master_data.py`, `doc_renderer.py`, `contracts.py`, `scenarios.py`, `orchestrator.py`), event engine (`events.py`), DB setup (`db_setup.py`), and ERD generator
- `backend/app/api/v4_source.py` — typed read-only source-system APIs (`scc_app` role)
- `backend/app/api/v4_admin.py` — admin config, generation, browse, event execution, and clock endpoints
- `backend/tests/test_v4_audit_exit.py` — automated Manager Round 2 Exit Checklist suite
- `frontend/` — React + TypeScript Control Center UI + `public/v4-erd.html`
- `v4- final/` — target v4.0 logical architecture & schema reference package

## Verification
Run against a **disposable test DB (`scc_v4_test`)** so live `scc_v4_mock` storage paths are never overwritten:
```powershell
$env:TEST_V4_DB_URL="postgresql+psycopg://scc_mock:<password>@127.0.0.1:5433/scc_v4_test"
$env:TEST_V4_DB_NAME="scc_v4_test"
$env:V4_APP_DB_PASSWORD="scc_app_local_readonly"
backend\.venv\Scripts\pytest.exe -v backend\tests\test_v4_schema_and_generator.py backend\tests\test_v4_events.py backend\tests\test_v4_audit_exit.py
```
