# Stage 03 Completion Report — Services Vertical (EAM/WFM/SES)

**Status:** VERIFIED (PASS — all Stage 03 acceptance gates and Stage 01–02 regressions passed)  
**Date:** 2026-12-21  
**Implemented Stage:** 3  
**Alembic Head Revision:** `003_services` (35 tables across 8 mock schemas)

---

## 1. Scope Implemented vs Deferred

### Completed (Stage 03)
- Alembic migration `backend/migrations/versions/003_services.py` wrapping `scc-handoff/schema/003_services.sql` plus named FK and filter indexes (`eam.assets`, `eam.work_orders`, `eam.completions`, `wfm.resources`, `wfm.assignments`, `wfm.time_entries`, `wfm.time_approvals`, `erp.service_entries`, and `erp.invoice_lines.service_entry_id`).
- ORM models (`backend/app/models.py`) and DTO serializers (`backend/app/serializers.py`) for all 8 Stage 03 tables plus `service_entry_id` on `InvoiceLine`.
- Stage 03 templates (`services`, `service_completion`, `timesheet`, `service_approval`) registered in `backend/app/documents.py`.
- Domain-validated Stage 03 fixture loader (`backend/app/generation.py`): `SUP-002`, `SVC-001`, `CON-003`, `CV-004` (`500.00/HOUR`), `PO-2001`, `AS-001`, `WO-001`, `COMP-001`, 6 resources/assignments, 106 original 8-hour time entries & approvals (`848.00` hours), independent `SES-001` (`880.00` hours), `INV-2001` (`440000.00` INR), and rendered PDFs (`DOC-CV-004`, `DOC-PO-2001`, `DOC-INV-2001`, `DOC-COMP-001`, `DOC-TIME-001`).
- Event handler `ADD_SERVICE_APPROVALS` (`backend/app/events.py`): appends `TE-0201`/`TE-0202` (`SUBSTITUTE`) and `TE-0203` (`OFFSITE`) with explicit authorized reasons and `approved_on = event.due_at.date()`, preserves the original 848 hours intact (total `872.00`), enforces assignment date windows and daily 24h cap, renders `DOC-SAPPR-WO-001` PDF, and links `WORK_ORDER` + each `TIME_ENTRY`.
- Read-only source APIs (`backend/app/api/source.py`): `eam/assets`, `eam/work-orders`, `eam/completions`, `wfm/resources`, `wfm/assignments`, `wfm/time-entries`, `wfm/time-approvals`, `erp/service-entries`.
- Integrity checks (`backend/app/validation.py`): added `WORK_ORDER`, `TIME_ENTRY`, `SERVICE_ENTRY` link target verification plus `wfm_time_approval_bounds`, `wfm_time_entry_within_assignment`, and `wfm_resource_daily_hours_cap` (14 checks total).
- Guarded reset (`backend/app/services.py`): deletes all Stage 03 tables in FK-safe order with `DELETE` tombstones.
- Frontend UI: enabled **EAM** and **WFM** tabs + `erp/service-entries` in `ExplorerPage.tsx` with clickable cross-system links; added `Dec 20 13:00 (Svc Evid +24h)` checkpoint button in `EventsPage.tsx`; updated `OverviewPage.tsx` to **Initialize Stage 03** and `Layout.tsx` footer.

### Deferred (Not Started — Requires User Authorization)
- **Stage 04:** Rebate and financial recovery (`004_recovery.sql`).
- **Stage 05:** Editable versioned configs, `CUSTOM_GOODS` generator, editable templates, full incremental cursor hardening.
- **Stage 06:** Optional availability/warranty (`005_optional.sql`), extra scenarios, background volume.

---

## 2. Exact Verification Commands & Results

| Check | Command | Result |
|---|---|---|
| Docker Compose rebuild & migrate | `docker compose up --build -d` | PASS (`003_services` migrated; `db`, `backend`, `frontend` healthy; `tsc --noEmit && vite build` clean) |
| Pytest suite (real PostgreSQL 17 `scc_mock_test`, Stages 01–03) | `backend\.venv\Scripts\pytest.exe backend -c backend/pytest.ini -v` | PASS (`14 passed, 1 warning in 17.72s`) |
| Live Stage 03 smoke | `backend\.venv\Scripts\python.exe scc-handoff/verification/smoke_live.py --stage 3 --reset` | PASS (`Stage 01`, `Stage 02`, `Stage 03`, and late replacement checkpoints) |
| Headless Chrome UI smoke | Playwright against `http://127.0.0.1:5173` | PASS (`CONSOLE_ERRORS=[]`, `PAGE_ERRORS=[]`) |

### Stage 03 Scenario Assertions Verified
- `106` initial time entries / approvals = `848.00` approved hours; `SES-001` = `880.00` accepted hours; `INV-2001` = `440000.00` INR → test-only oracle `16000.00`.
- Clock advance to `2026-12-20T13:00:00Z` executed prior Stage 02 events + `add-service-evidence` → `109` approvals = `872.00` approved hours (`TE-0201`/`TE-0202` `SUBSTITUTE`, `TE-0203` `OFFSITE`) → test-only oracle `4000.00`.
- Rendered `DOC-SAPPR-WO-001` PDF verified via SHA-256 download.
- Invalid WFM event (`work_on` outside assignment window) rejected (`422 INVALID_DATE`), rolled back cleanly, recorded `FAILED` (`attempts=1`).
- `invariants.sql` and `invariants_stage03.sql` returned 0 violations; `/api/v1/admin/validation` returned **`14 passed, 0 failed`**.

---

## 3. UI Screenshots
Saved under `docs/progress/screenshots/stage03/`:
- `01_overview_stage03.png`
- `02_events_stage03.png`
- `03_explorer_wo_detail.png`
- `04_explorer_wfm.png`

---

## 4. Next Step
Stopped after Stage 03. Ready for **"Implement Stage 04"** (rebate and financial recovery vertical) when instructed.
