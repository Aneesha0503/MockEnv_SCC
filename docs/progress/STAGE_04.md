# Stage 04 Completion Report — Rebate and Financial Recovery Vertical

**Status:** VERIFIED (PASS — all Stage 04 acceptance gates and Stage 01–03 regressions passed)  
**Date:** 2026-12-21  
**Implemented Stage:** 4  
**Alembic Head Revision:** `004_recovery` (39 tables across 8 mock schemas)

---

## 1. Scope Implemented vs Deferred

### Completed (Stage 04)
- Alembic migration `backend/migrations/versions/004_recovery.py` wrapping `scc-handoff/schema/004_recovery.sql` (`erp.claims`, `erp.settlement_agreements`, `erp.credit_notes`, `erp.credit_applications`) plus named FK indexes. Total: **39 tables** across 8 mock schemas.
- ORM models (`backend/app/models.py`) and DTO serializers (`backend/app/serializers.py`) for `Claim`, `SettlementAgreement`, `CreditNote`, and `CreditApplication`.
- Registered `rebate` and `credit` templates in `backend/app/documents.py`.
- Domain-validated Stage 04 fixture loader (`backend/app/generation.py`): `SUP-003`, `MAT-002`, `CON-004`, `CV-005` (`2%` retrospective paid-spend rebate), 12 paid 2025 steel invoices summing to `25000000.00` INR, separate open Dec 2026 invoice `INV-3013` (`2000000.00`), prior applied credit `CLM-3001`/`SET-3001`/`CR-3001`/`CA-3001` (`300000.00`), and all 41 Stage 04 PDFs (including `DOC-CV-005` and `DOC-CR-3001`).
- Recovery event handlers (`backend/app/events.py`):
  - `CREATE_APPROVED_CLAIM` (`rebate-claim-approve`, `2026-12-21T09:00:00Z`): `CLM-3002` claimed `200000.00`, approved `180000.00`.
  - `AGREE_SETTLEMENT` (`rebate-settlement`, `2026-12-22T09:00:00Z`): `SET-3002` agreed `150000.00` (enforces `<= approved_amount`).
  - `ISSUE_CREDIT` (`rebate-issue-credit`, `2026-12-23T09:00:00Z`): `CR-3002` issued `150000.00` (enforces `<= agreed_amount`) + renders `DOC-CR-3002` PDF linked to `CREDIT` and `SETTLEMENT`.
  - `APPLY_CREDIT` (`rebate-apply-credit`, `2026-12-24T09:00:00Z`): `CA-3002` applied `120000.00` to `INV-3013` (enforces same supplier, `applied_on >= issued_on`, credit balance, and combined payment+credit invoice balance).
- Read-only source APIs (`backend/app/api/source.py`): `erp/claims`, `erp/settlement-agreements`, `erp/credit-notes`, `erp/credit-applications`.
- Integrity checks (`backend/app/validation.py`): added `CLAIM`, `CREDIT`, `SETTLEMENT` link targets plus all 5 `invariants_stage04.sql` checks (**19 checks total**).
- Guarded reset (`backend/app/services.py`): deletes recovery tables in FK-safe reverse order with `DELETE` tombstones.
- Frontend UI: added recovery resources & clickable FK/doc links in `ExplorerPage.tsx`, added `Dec 24 09:00 (Rebate Apply)` checkpoint in `EventsPage.tsx`, updated `OverviewPage.tsx` and `Layout.tsx` to Stage 04.

### Deferred (Not Started — Requires User Authorization)
- **Stage 05:** Editable versioned configs, `CUSTOM_GOODS` generator, editable templates, full incremental cursor hardening.
- **Stage 06:** Optional availability/warranty (`005_optional.sql`), extra scenarios (`G04/G05`, `S03/S04`, `R02`), background volume.

---

## 2. Exact Verification Commands & Results

| Check | Command | Result |
|---|---|---|
| Docker Compose rebuild & migrate | `docker compose up --build -d` | PASS (`004_recovery` migrated; `db`, `backend`, `frontend` healthy; `tsc --noEmit && vite build` clean) |
| Pytest suite (real PostgreSQL 17 `scc_mock_test`, Stages 01–04) | `backend\.venv\Scripts\pytest.exe backend -c backend/pytest.ini -v` | PASS (`16 passed, 1 warning in 32.44s`) |
| Live Stage 04 smoke | `backend\.venv\Scripts\python.exe scc-handoff/verification/smoke_live.py --stage 4 --reset` | PASS (`Stage 01`, `Stage 02`, `Stage 03`, `Stage 04`, and late replacement checkpoints) |
| Headless Chrome UI smoke | Playwright against `http://127.0.0.1:5173` | PASS (`CONSOLE_ERRORS=[]`, `PAGE_ERRORS=[]`) |

### Stage 04 Scenario Assertions Verified
- Eligible 2025 paid steel spend = `25000000.00` INR (`12` payments); `INV-3013` (`2000000.00` INR, Dec 2026) excluded.
- Test-only oracle: entitlement `500000.00`, initial applied `300000.00` → initial outstanding `200000.00`.
- After `2026-12-24T09:00:00Z`: `CLM-3002` (`200000.00` claimed / `180000.00` approved), `SET-3002` (`150000.00`), `CR-3002` (`150000.00` + `DOC-CR-3002` PDF), `CA-3002` (`120000.00`) → remaining agreed `30000.00`, total applied `420000.00`, overall unrecovered entitlement `80000.00`.
- Overapplication (`CREDIT_OVERAPPLICATION`) and wrong-supplier (`SUPPLIER_MISMATCH`) credit applications rejected with `422` and rolled back cleanly.
- `invariants.sql` + `invariants_stage03.sql` + `invariants_stage04.sql`: 0 violations; `/api/v1/admin/validation`: **`19 passed, 0 failed`**.

---

## 3. UI Screenshots
Saved under `docs/progress/screenshots/stage04/`:
- `01_overview_stage04.png`
- `02_events_stage04.png`
- `03_explorer_credit_detail.png`
- `04_explorer_credit_apps.png`

---

## 4. Next Step
Core demo verticals (Stages 01–04) are now complete and verified. Stopped after Stage 04. Ready for **"Implement Stage 05"** (config editing, reliable integration, and hardening) when instructed.
