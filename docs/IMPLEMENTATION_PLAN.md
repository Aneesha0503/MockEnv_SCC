> **Superseded Historical Reference:** `scc-handoff/` is the authoritative implementation baseline. This earlier Phase 01 document is preserved for context only and is superseded wherever it conflicts with `scc-handoff/`.

# Phase 01 — Implementation plan and review register

All phases below are proposals; each requires authorization before proceeding. The present phase produces design only. Acceptance includes executed evidence, not code generation alone.

| Phase | Deliverable / dependencies | Acceptance evidence |
|---|---|---|
| 01 | Architecture, dictionary, workflows, scenarios and review | Review decisions and coherent cross-document traceability; no implementation |
| 02 | Local app skeleton, mock-only PostgreSQL, first migrations, safe config | Clean startup/migration and unsafe-reset rejection on documented local setup |
| 03 | Reference, CLM and meaningful contract documents | Seeded supplier → contract → version → document; version/effective dates, checksum and reproducibility tests |
| 04 | Goods vertical including minimal source reads | G01–G05 connected contract → PO → receipt → QMS → invoice → payment, partial replacement/hold; integration and source API tests |
| 05 | Service vertical | S01–S04 EAM/WFM → acceptance → invoice, exceptions and SLA with tests |
| 06 | Recovery vertical | R01–R03 claims, credit and settlement allocation, no double counting; exact arithmetic and reversal tests |
| 07 | Complete read-only APIs and protected administration | Auth, documented filters, cursor pagination, updated-since overlap, delete/reset behavior and file downloads tested |
| 08 | Synthetic clock, runner, ledger, replay and reset | Idempotency, concurrent events, transaction failures, reset epoch and reproducible replay tests |
| 09 | Configurable background generation and historical coverage | Volume targets, 12-month coverage, isolated controlled fixtures and consistency validation |
| 10 | Packaging, documentation and validation | AC01–AC18 mapped to executed tests, local installation, restart/backup and honest limitations |

Early verticals must expose enough read-only source records to validate real integrations; phase 07 completes the API rather than delaying all APIs. Phase 02 should migrate only tables needed next, not implement the full catalog at once. Automation and clock can be built minimally with a vertical when needed, completed in phase 08. Subsequent phases never begin automatically.

## Requirements review and approval register
| Issue | Alternatives / recommendation | Impact and approval |
|---|---|---|
| SCC technical reference proposes cursor change access while mock spec names `updated_since` | Recommend both, with transactional change ledger and reset epoch; timestamps alone can miss concurrent updates | Material API and schema addition; approve semantics and retention |
| R01 eligible spend and settlement basis undefined | Specify period, invoice vs paid basis, credits/returns, exclusions and timing in fixture; recommend paid eligible spend in INR and 300k applied settlement | Business assumption; approve before generation |
| R03 120k realization instrument unspecified | Cash repayment or credit applied to invoice; recommend applied credit with explicit allocation | Affects evidence and accounting; approve |
| G03 deadline and S02 applied adjustment appear only in SCC reference | Recommend optional illustrative checkpoints; preserve mandatory spec outcomes | Confirm before making canonical |
| Contract version and scope/precedence under-specified | One buyer/supplier initially; scoped effective versions and ambiguous overlap flagged; alternatives include party/scope junction tables | Approve initial limitation and applicability conventions |
| Financial scope lacks taxes, FX, cancellations and overpayments detail | Recommend same currency per transaction, no FX or tax initially; reversals and partial applications required | Approve limitation; no silent currency conversion |
| API access, reset and retention undefined | Recommend loopback-local token roles, admin separation, mock DB identity guard, append-only run history; formal credential strategy open | Approve threat model and operational policy |
| Large catalog vs early workflows | Keep necessary catalog as logical target; defer physical tables until needed; consolidate duplicate mappings/metadata | Approval of catalog changes and phases |
| Source change history and document consistency | Use transaction ledger, staged file + reconciliation; alternatives timestamp polling or object store | More complex than timestamp-only, but avoids omissions; approve |
| UC4 conflicts with broader SCC MVP reference | Mock spec explicitly makes it future; defer external data, preserve currency/date extensibility | No implementation without separate approval |

Essential: connected sources, exact amounts/quantities, versioned documents, controlled scenarios, read-only APIs, reproducible simulation and validation. Optional/deferred: external feeds, broader ERP replicas, real provider connectors, advanced search, UI and AI. Risks: ambiguous business rules, unrealistic data, concurrency, cross-resource crash consistency, historical change semantics and source/API leakage of fixtures. Acceptance criteria AC01–AC18 in the specification remain the project completion baseline; no claim of passing them is made now.

**Phase 01 review limitation:** The dictionary is an initial logical catalog, not a complete migration-ready specification. Enumerated states, detailed per-column constraints and generation rules, some evidence links and credit application modeling still require completion and approval; see DATA_MODEL.md. Phase 02 is not ready to start on this draft.
