# SCC mock environment — implementation handoff v1.0 (20 Dec 2026)

This folder is a build-ready **design + executable reference fixtures**, not a finished application. Extract the entire `scc-handoff/` directory into the root of your existing Codex/Antigravity repository. Keep your earlier design documents as history. This handoff supersedes their implementation priorities and schema proposals when they conflict; it does NOT supersede SCC's business scope.

## Start without another planning round

In your coding agent's chat, send:

> Read scc-handoff/AGENTS.md, README_FIRST.md, ARCHITECTURE.md and ROADMAP.md. Implement Stage 01 only. Use the supplied SQL, fixture definitions, templates and API contracts. Run every Stage 01 gate and fix actual failures. Write the stage report. Do not stop after producing another plan.

Then, after a passing stage report: **Implement Stage 02**, **Implement Stage 03**, etc. Each instruction authorizes that stage; further stages must not start automatically. No manual review of each minor technical decision is needed. The agent must stop on a failed gate it cannot resolve, not claim success.

For persistent instructions, merge the repository's existing root AGENTS.md with the short delegation rule: "For mock implementation, read scc-handoff/AGENTS.md and ROADMAP.md; the handoff governs bounded implementation and the requested stage." Do not overwrite unrelated repo instructions. Do not edit historical files to disguise drift.

## Files and authority
- AGENTS.md: scope, engineering and autonomy rules.
- ARCHITECTURE.md: physical/logical architecture, state and safety.
- DOMAIN_AND_SCENARIOS.md: fictional manufacturer, source ownership, exact story values, scope/exclusions.
- schema/*.sql: staged PostgreSQL schema baseline. Use Alembic revisions wrapping these SQL files (one statement at a time or reviewed equivalent migration). Exact table/field names form the reference contracts. Do not execute raw DDL against an unknown DB.
- fixtures/FIXTURES.md, build_fixtures.py, source_rows.json, document_recipes.json, events.json, oracle.json, config.json: exact deterministic scenario inputs + private test oracle. Generated fixture files are included. **Never serve private configs/facts/oracle through source APIs.**
- templates/: original synthetic content with named placeholders, version 1. Render using supplied render_reference.py or equivalent; validate placeholder mappings. No real signatures or company assertions.
- API_AND_EVENTS.md: endpoints, source schemas, event commands, reset and incremental contract.
- UI_AND_CONFIG.md: five views, safe config semantics, status and rendering.
- ROADMAP.md: stage order, executable gates, expected visible demonstrations.
- verification/: package check, live HTTP smoke check, SQL invariants. These are starting checks, not sufficient replacement for the agent's application tests.
- TEST_MATRIX.md: precise acceptance tests + expected behaviours.
- DECISIONS.md: fixed vs delegated choices, discrepancy policy, limitations.

## Scope & quick milestone
Stage 01 must open a real UI, initialize a minimal fictional automotive supplier, render/download a contract, browse a connected goods procurement transaction and return it on source APIs. Stage 02 adds quality replacement, simulated invoice email and visible event history. Stage 03 services; 04 rebate and settlement; 05 hardening/configuration/incremental ingestion; 06 optional cases and dataset expansion. Stage 01-04 are the core demo; Stage 05 is required before claiming robust ongoing monitoring. No time estimate is guaranteed. Prioritize an honest visible result over breadth.

This is an engineering baseline, not a production ERP. SQL has explicit constraints, but multi-row invariants are application transactions and tests. No PostgreSQL server was available during authoring; the coding agent MUST run clean migrations and integration tests on its own PostgreSQL instance. Package fixture arithmetic/rendering checks are provided separately.

## Reference checks (run now even before app)
From repo root, using Python 3.12 or compatible:
- python scc-handoff/fixtures/build_fixtures.py
- python scc-handoff/verification/check_fixtures.py
- python -m pip install -r scc-handoff/verification/requirements-reference.txt (venv only, if needed)
- python scc-handoff/verification/render_reference.py --out ./tmp/reference-pdfs
- python scc-handoff/verification/validate_config.py

Use scripts as source/checks; adapt to app tests. After app starts, on disposable local mock environment: SOURCE_API_KEY and ADMIN_API_KEY set, python scc-handoff/verification/smoke_live.py --stage 1 --reset (or current implemented stage up to 5). --reset authorizes guarded reset, not for real data. SQL invariants files run via psql only after correct migrations. Review VERIFICATION_REPORT for actual authoring checks vs outstanding live checks.
