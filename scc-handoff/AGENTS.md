# Agent implementation rules for SCC mock environment

Use the repository's existing root instructions too. This file governs the mock implementation. Read README_FIRST, ARCHITECTURE, ROADMAP, relevant scenario/SQL/API/UI/test docs before a stage. User authorization “implement Stage N” is sufficient to execute that stage and repair defects. No approval for ordinary reversible implementation choices. Stop only for a genuine blocker, conflicting mandatory requirements, risky destructive operation outside the mock scope, or failed acceptance gate you cannot repair.

## Scope
Independent fictional automotive enterprise; mock source facts only. Do not create SCC compliance findings, obligation extractor, SCC knowledge model, AI investigation, recovery decisions, or expose oracle/private generation values to source API. No actual Toyota dataset, proprietary interface, external email delivery, paid API, cloud deployment, runtime LLM, workflow builder, full ERP clone. UI is a control center and read-only source explorer, not editable enterprise tables.

## Implementation discipline
- Inspect existing code and preserve user changes. Earlier 88-table catalog is reference only; this handoff is the implementation baseline. Reuse functioning components; document necessary deviations with migration and API compatibility impact.
- Build exactly one requested stage, run real tests, repair failures, rerun. Never stop after a plan when implementation authorized. Do not begin a later stage without a user instruction.
- Use React/TS/Vite, Python/FastAPI, Pydantic, SQLAlchemy/Alembic, PostgreSQL, Docker Compose, persistent local files. Prefer minimal CSS/reusable components. Pin compatible versions, record them; do not add infrastructure unless a demonstrated need.
- Implement SQL staged tables, monetary NUMERIC and Decimal, named FKs and indexes, validated service writes in one transaction; preserve original business records. Source IDs stable; no synthetic scenario IDs exposed. Use fixed UTC business clock; wall time separate.
- Private facts store is authoritative for generating after a contract version is rendered. Do not substitute a second random price. Public CLM only metadata + documents; PO records may reflect stale configured price intentionally. Scenario runner modifies business data, never SCC outcomes.
- Configuration inputs are typed, constrained, previewed, versioned. Editing defaults affects future runs, not existing records. Historical reset is explicit and restricted to verified mock DB/storage. No generic YAML/code execution via UI; no arbitrary editable business records.
- Source API read-only; separate admin key; no real email. Mask sensitive/internal data. File paths relative, allowlisted, checksums verified. Never expose test fixtures/oracle via public routes. Bind local; document limitations.
- Reuse templates with parameter validation; render original realistic documents from persisted facts, preserve bytes/version; stage files and clean interrupted writes.
- Derive events from committed transactions; persistent job/rule execution, idempotency; simulated clock advancement creates no surprise events; only supported types/actions. No framework-heavy worker.
- Run clean migration on real PostgreSQL, package fixture check, unit/business tests, API integration, frontend build, and actual UI/browser smoke. Report exact commands and outputs, including failures/skips. Generated ≠ tested. Do not fake test evidence.

## Stage report
Create docs/progress/STAGE_0N.md: scope, files, migration revisions, completed vs deferred, exact commands/results, dataset counts, UI path and screenshots if available, sample source API outputs, known limitations, next-stage prerequisites. If a test fails, identify root cause, fix and rerun; if environment blocks a mandatory test, mark stage NOT VERIFIED and give one focused resolution. Only user decides whether to progress. Do not commit/push/deploy externally without explicit permission.
