> **Superseded Historical Reference:** `scc-handoff/` is the authoritative implementation baseline. This earlier Phase 01 document is preserved for context only and is superseded wherever it conflicts with `scc-handoff/`.

# Phase 01 — Architecture

**Status: proposed for review, 20 December 2026.** No implementation or decision approval is implied. The governing source is [MOCK_EVIRONMENT_SPECIFICATION](MOCK_EVIRONMENT_SPECIFICATION.md); its on-disk spelling differs from the governance reference. [SCC technical reference](SCCreferences/SCC_Technical_Architecture_Reference.md) is proposed SCC context, not authority to add SCC features here.

## Purpose and boundaries
A standalone synthetic manufacturer provides realistic, source-owned evidence to an independently executable SCC. ERP owns procurement and AP, CLM contracts, QMS inspections and dispositions, EAM maintenance, WFM contractor time, DMS documents. Reference holds synthetic organizational fixtures; simulation holds operational control state. SCC owns ingestion, extracted obligations, verification, findings, exposure, dashboards and recovery decisions. Enterprise claims and approved settlements are source facts, not SCC findings. UC4 is future work.

```mermaid
flowchart LR
  CFG[Configuration and seed] --> GEN[Lifecycle generator]
  GEN --> SVC[Enterprise domain services]
  CLOCK[Synthetic clock] --> RUN[Scenario runner]
  RUN --> SVC
  SVC --> DB[(PostgreSQL: source schemas)]
  SVC --> DOC[Document generator]
  DOC --> FS[(Local persistent files)]
  DOC --> DB
  DB --> API[Read-only source API]
  FS --> API
  API --> SCC[Separate SCC application]
  ADM[Protected simulation administration] --> RUN
  TEST[Isolated test oracle] -. compare .-> SCC
```

## Physical arrangement and responsibilities
One Python/FastAPI process provides source routes, application services and protected local administration, backed by one mock PostgreSQL database and persistent document volume. Generator and runner use the same domain services and transactions as simulation; they may run as CLI processes. SQLAlchemy/Alembic, Pydantic, pytest, local Compose and exact arithmetic are specified stack proposals; version locking follows compatibility checks. No message broker or independent enterprise services. SCC has its own database and credentials. Local only; protect admin separately and make source credentials read-only. No direct SCC database access.

Separate schemas `reference`, `erp`, `clm`, `qms`, `eam`, `wfm`, `dms`, `simulation`; cross-schema foreign keys in the shared mock DB express trusted fixture relationships, not production integration contracts. Logical APIs `/api/v1/{erp,clm,qms,eam,wfm,dms}` expose source IDs, business and update times. System identity mappings are fixtures, not a general entity-resolution service.

## Change retrieval and reset (proposed)
Stable cursor ordered by a monotonic committed change sequence is preferable to offset and timestamps alone; retain `updated_since` with inclusive overlap and deterministic ordering. A transactionally written append-only source change ledger with tombstones prevents missed updates/deletes and pagination races. Cursor contains sequence and scope; consumers persist only after processing. Source records also expose timestamps. Define reset epoch: old cursors return an explicit reset-required response and consumers resnapshot. Sequence allocation alone is not commit order under concurrency: serialize publication with a locked counter held until transaction commit, or implement an equivalent commit-safe scheme. Administrative reset must check explicit mock-only database identity and storage root; reject unsafe targets. Event idempotency and source changes commit together. Event history survives normal replay; reset creates a new run/epoch and archives prior run history. Atomic DB and filesystem writes require staged files, atomic rename and reconciliation of interrupted operations; a DB transaction alone cannot guarantee both.

## Review points and trade-offs
- Proposed cursor ledger improves reliability over timestamp-only API and aligns SCC reference; adds storage and reset semantics. Approval requested.
- Specification asks future source interfaces and administrative endpoints; exact pagination, cursor expiry, authentication and deployment identity remain contracts to approve before implementation.
- Contract version applicability is a business fact requiring scoped dates and precedence, not a single blanket FK. Terms can be document-only. Record a PO's cited contract and version if known, never infer validity from a foreign key.
- Stable source APIs expose only real simulated business records, not scenario labels, generator flags, expected findings or oracle. Scenario metadata is protected. No paid infrastructure, LLM, UI or SCC logic.
- Local persistent files carry relative paths under an allowlisted root, immutable versions, content type and SHA-256; reject traversal and verify hashes on read. Missing files return a clear error. Local access controls are proposed, with exact authentication method unresolved.

## Acceptance and limitations
Architecture is a design only. Validate access separation, pagination under concurrent updates, deletions, reset, replay, file failures and independent startup in future phases. Database and workflows are specified in companion documents. The specification's example paths differ from SCC reference `/mock-*`; recommend mock specification paths and a future adapter rather than claiming compatibility. No external integration or live communication.
