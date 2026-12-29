# Architecture and execution contracts

```mermaid
flowchart TD
 U[Control Center] --> A[Admin REST + validated configuration]
 A --> CG[Contract generator]
 A --> BG[Business generator]
 A --> EV[Event runner and synthetic clock]
 CFG[(Versioned config/templates)] --> CG
 CFG --> BG
 CG --> F[(Private generated contract facts)]
 F --> BG
 CG --> DMS[(Public CLM metadata + documents)]
 BG --> SRC[(ERP, QMS, EAM, WFM facts)]
 BG --> DOC[Business document renderer]
 DOC --> DMS
 SRC --> EV
 EV --> BG
 EV --> DOC
 SRC --> API[Read-only source API]
 DMS --> API
 API --> SCC[Independent SCC]
 SRC --> U
 DMS --> U
```

One FastAPI service serves routes and calls domain services. One worker process or controlled scheduler executes jobs, using the same services. DB remains the source of truth; no ephemeral in-memory authoritative state. React UI invokes admin/control endpoints and reads source endpoints; do not mix control DTOs with source DTOs.

## Repository layout (adapt existing, no unnecessary rewrites)
```
backend/app/{main,settings,db,models,api,services,generation,events,documents}.py
backend/migrations/
backend/tests/
frontend/src/{pages,components,api}/
storage/ (mounted private data; never commit)
docs/progress/
scc-handoff/ (immutable baseline)
compose.yaml
.env.example
```
Compose services db, backend, frontend, optionally worker (same backend image). Default ports backend 8080, UI 5173; db 5432 mapped locally only if needed. Env MOCK_DB_URL, MOCK_DB_NAME (default scc_mock), SOURCE_API_KEY, ADMIN_API_KEY, STORAGE_ROOT, FRONTEND_ORIGIN. Separate source/admin keys, bind loopback. .env.example only placeholders, fail on identical tokens or missing required settings. Source API auth does not imply DB access. Admin controls cannot reach unrelated DBs or paths.

## Data lineage
1. Save validated immutable config revision, template version; initialize run and seed identities.
2. For each contract version create private typed facts + draft rendered document, register CLM metadata and document version. Persist source public facts & private facts together. Facts include all relevant prices, deadlines, clauses and rates; version accessible only internally. Public metadata contains executed and effective dates, references, not extraction results.
3. Business generator consumes a specific persisted version and actual prerequisite records. Distinguish effective contract version selected by date from PO cited version; intentional stale PO config can reference v1 while effective v2 applies.
4. Create source facts (PO → receipt/inspection OR service acceptance → invoice/allocations → payment/credit); source fields must be internally consistent. Deliberate divergence from contract eligibility is not a data-integrity defect. Amounts Decimal, quantize INR line amount half-up to 0.01; sum rounded lines. No tax. Positive amounts/durations, no negative reversal unless explicitly supported in Stage 06.
5. Render document from persisted facts; use exact source IDs and amounts, document-only clauses in contract. Staged file under safe root; atomic rename to immutable path and checksum. DB commit and filesystem are not one atomic transaction: write file before DB commit, roll back metadata on failure; orphan sweeper only under known mock run storage directory, never remove arbitrary files. Serving verifies path, existence and hash. No ordinary source writes on failed transaction.
6. Insert public changes and internal events transactionally with source writes; event consumer retries idempotently. Business clock on run, not system audit time. Only one source mutator at once via transaction advisory lock (same fixed key across generator/event/reset); ordered change sequence allocated within locked transaction. Retain changes across stages, reset increments epoch and invalidates old cursors. Stage 01 full API snapshot sufficient, log changes from first write; Stage 05 validates cursor behaviour.
7. Trigger engine handles only listed events/actions. Event rules are validated config, not executable user code. For a source invoice creation, emit business event; invoice document generated first or rule waits on committed document reference. Stable unique execution key (epoch, event_id, rule_revision, action). No real email. Event in-progress lease + retry bounded, all domain writes protected by idempotency key and unique refs; on retry don't create duplicates. Pause stops future execution, advance time is explicit, no host time-driven business changes by default.
8. Control config edits create new versions; draft invalid input not activated. Initial run config snapshot fixed, future event rules can use a separately versioned active config revision; old scheduled events retain their bound revision. Config/template defaults never rewrite persisted contracts or business records. Full reset destructive only if explicitly confirmed with verified database identity, STORAGE_ROOT and run epoch; reset source rows in transaction, archive event/run status and remove files only under approved old epoch root, no truncate outside mock. Source APIs return reset-required on cursor mismatch.

## Ownership
Reference/ERP own supplier, plant, item. CLM owns published contracts/versions. Private control facts not visible from source API. ERP owns PO, physical receipt (QMS accepts/rejects), service acceptance (EAM/WFM support), invoices, AP controls, payment/credit and commercial claims. QMS owns inspections and replacement links. EAM owns assets, work orders and completion; WFM owns resources/time approval; DMS owns source document bytes and links. Control owns config/clock/jobs/events/change ledger/oracle isolation. SCC owns all compliance calculations/findings, not here.

## Validation levels
Configuration errors: reject before start. Source-internal integrity: transaction fail and rollback, report error. Business divergence against contractual terms: intentional and permitted (e.g., stale price, quality rejected yet billed, approved SES broader than time evidence). Do not “repair” these into compliant records. Oracle used only by tests. No data validated as production truth; scenario precision and test gates verify synthetic scope.
