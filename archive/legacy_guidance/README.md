# Legacy Guidance Archive

This directory stores pre-v4 historical design documents, Phase 01 specifications, Stage 01–05 progress logs, and retired `KAW`/`Kaveri` schema artifacts.

None of the files here are referenced by the running application (`backend/`, `frontend/`, or `compose.yaml`). They are retained strictly for historical reference, auditability, and comparison against the v4 design.

## Contents
- `docs/` — Phase 01 mock environment specifications, older SCC reference docs (`references/`), and Stage 01–05 progress logs/screenshots (`progress/`). The duplicate `docs/progress.zip` archive was removed during cleanup.
- `database_schema_excel/` — Retired `KAW`/`Kaveri` Excel schema sheets and ERD diagrams (`KAW_Enterprise_ERD.{html,png,svg}`).
- `SCC_Document_Maker_Design_v2.md` — Design document for the v2 document maker (runtime implementation lives in `backend/app/doc_maker/`).
- `MOCK_ENV_OVERVIEW.md` — Earlier snapshot overview of the mock environment.

## Active Sources of Truth
- **Target v4 architecture & logical schema:** `v4- final/`
- **Currently running application baseline & runtime assets:** `scc-handoff/`, `SCC_Contractual_Knowledge_Library_v0.2/`, and `SCC_Document_Template_Library_v0.1/`
