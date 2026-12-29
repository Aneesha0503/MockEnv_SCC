# SCC — Technical Architecture Reference

Status: v0.2 proposed, 15 December 2026. Source basis: SCC.md; Phase 01–05 reference files; Phase 06 technical architecture conversation. User constraint (confirmed): no cloud deployment or paid cloud subscriptions. Local synthetic-data working prototype is the delivery target; original SCC.md deployable wording requires alignment. No new paid inference/API subscription assumed. No architecture implementation, model benchmark, customer validation or delivery feasibility verification has occurred. January 18, 2027 remains a target.

## Scope and architecture
- Modular monolith with shared Python backend codebase, FastAPI API, separate background worker/scheduler, React/TypeScript/Vite frontend, PostgreSQL, persistent local document storage, lightweight logical mock source API/simulator. Internal components are not independently deployed services or agents. Local Docker Compose or native processes; no cloud VM, managed hosting, managed storage or paid cloud dependencies. Cloud budget and deployment plan removed.
- AI handles semantic extraction, candidate evidence links, bounded investigation and grounded explanation. Deterministic logic owns exact money, quantity, deadlines, applicability and settlement; application owns state, permissions and orchestration; authorized people validate consequential interpretations and approve actions.
- All previous scope limits remain: synthetic/approved public data only; no real supplier messages, production write-back, live recovery, general enterprise reconciliation. Minimum trusted cross-source assurance correlation remains unresolved D-01 / FD-D03 context; not general source correction.

```mermaid
flowchart TD
    src["Mock enterprise sources<br/>ERP · CLM · QMS · EAM · Workforce · Documents"]
    ad["Source adapters and evidence preparation"]
    ct["AI contract extraction<br/>authorized review"]
    prep["Prepared operational<br/>and financial evidence"]
    ctx["Approved obligations + correlated context"]
    ver["Deterministic verification"]
    inv["Bounded AI investigation<br/>scoped tools + recalculation"]
    fnd["Findings · review · actions · fulfillment"]
    api["FastAPI application services"]
    ui["React / TypeScript workspaces"]
    src --> ad
    ad --> ct
    ad --> prep
    ct -->|Approved terms| ctx
    prep -->|Linked evidence| ctx
    ctx --> ver
    ver -->|Discrepancy| inv
    ver -->|Other outcomes| fnd
    inv -->|Investigation result| fnd
    fnd --> api
    api --> ui
```

```mermaid
flowchart TD
    user["Browser on local machine"]
    web["React UI<br/>same-origin local proxy"]
    api["FastAPI API"]
    worker["Python worker<br/>and scheduled job producer"]
    mock["Mock source API<br/>scenario runner"]
    sdb["Mock enterprise database"]
    adb["SCC database"]
    fs["Original files<br/>persistent local volume"]
    model["Model adapter<br/>conditional inference"]
    user --> web
    web --> api
    api --> adb
    worker --> adb
    worker -->|Read only| mock
    mock --> sdb
    api --> fs
    worker --> fs
    worker -->|LLM calls| model
```

## Stack and boundaries
- React + TypeScript + Vite; shadcn/ui/Tailwind, TanStack Table/Query, Recharts. Shared list/detail, evidence, review, metric and audit components. Backend is authoritative; API permissions and state transitions cannot be enforced solely in UI. Poll active jobs/dashboard ~5–10 s (provisional); show source freshness; SSE optional later.
- Python + FastAPI + Pydantic + SQLAlchemy + Alembic; exact versions to lock after compatibility checks. PostgreSQL NUMERIC / Python Decimal for material financial amounts. pypdf and Python email parser for digital PDFs/EML; optional local layout/OCR only after validation. pytest, Vitest, Playwright, Git; local Compose or native processes.
- Modules: identity, sources, evidence, contracts, obligations, context, verification, investigation, findings, workflow, recovery, monitoring, analytics, audit. API → application service → domain logic → persistence. Worker and AI tools invoke same services. Repository candidate: frontend/, backend/app/{api,modules,domain,ai,workers,infrastructure}, migrations/tests, mock-enterprise/{adapters,generators,scenarios,fixtures}, evaluations/, docs/, AGENTS.md, compose.yaml, README.md.
- One local PostgreSQL instance, separate mock enterprise DB (ERP/CLM/QMS/EAM/workforce schemas) and SCC DB. Separate read-only source credentials and simulator write identity; explicit adapters. SCC owns evidence, approved obligations, versioned evaluations, investigations, findings, workflow, jobs and audit. Source systems own transactions. Local persistent files/volumes with metadata and original version; backup/restore and restart testing. No graph DB required. PK/FK, many-to-many allocations, currency/UOM, exact rounding and temporal rules to define in Phase 07.

## Evidence and contract intelligence
```mermaid
flowchart TD
    a["Register file, preserve original"]
    b{"Readable format?"}
    c["Digital PDF<br/>text by page"]
    d["Email<br/>body and attachments"]
    e["Scan / unsupported<br/>optional OCR or manual"]
    f["Prepare clauses, tables and source locations"]
    g{"Usable for intended purpose?"}
    h["Search and extraction"]
    i["Record limitation / review"]
    a --> b
    b -->|PDF| c
    b -->|EML| d
    b -->|Scan| e
    c --> f
    d --> f
    e -->|Not supported| i
    e -->|If OCR validated| f
    f --> g
    g -->|Yes| h
    g -->|No| i
```

```mermaid
flowchart TD
    a["Prepared contract family<br/>and supported schemas"]
    b["LLM structured extraction"]
    c["Validate schema and source references"]
    d{"Supported and sufficiently clear?"}
    e["Manual assessment / retry"]
    f["Authorized contractual review"]
    g{"Approved?"}
    h["Revise candidate"]
    i["Versioned active obligation"]
    j["Verification engine"]
    a --> b
    b --> c
    c --> d
    d -->|No| e
    d -->|Yes| f
    f --> g
    g -->|Revise| h
    h --> f
    g -->|Yes| i
    i --> j
```

Preserve original identity/version, source record, event and ingestion times, page/section/excerpt, processing and extraction history. Readability ≠ authority or applicability. Digital PDFs with selectable text first; scanned PDF completeness not established. Candidate extraction must satisfy typed schemas and source reference validation, then authorized interpretation review. Missing effective date, ambiguous precedence or unsupported clause → review; never silently activate. Supported patterns: fixed unit price, accepted-only payment, replacement, hourly rate, staffing, availability, retrospective rebate, warranty. LLM extracts parameters, not executable financial rules. Approved amendment version applies to relevant contexts; preserve historical interpretations and evaluations.

## Evidence retrieval and verification
```mermaid
flowchart TD
    a["Evidence retrieval request"]
    b["Enforce scope and permissions"]
    c{"Evidence type?"}
    d["Parameterized relational query"]
    e["Exact document / clause lookup"]
    f["Full-text search<br/>optional semantic ranking"]
    g["Evidence with source references"]
    h["Verification or investigation"]
    a --> b
    b --> c
    c -->|Transactions| d
    c -->|Known reference| e
    c -->|Document topic| f
    d --> g
    e --> g
    f --> g
    g --> h
```

```mermaid
flowchart TD
    a["Approved obligation + context + check version"]
    b{"Applicable and due?"}
    c["Not applicable / not due / uncertain"]
    d{"Evidence sufficient and inputs valid?"}
    e["Insufficient / invalid / review"]
    f["Deterministic calculation"]
    g{"Condition satisfied?"}
    h["Compliant evaluation"]
    i["Potential discrepancy<br/>investigate controls"]
    j["Persist versioned evaluation"]
    a --> b
    b -->|No / uncertain| c
    b -->|Yes| d
    d -->|No| e
    d -->|Yes| f
    f --> g
    g -->|Yes| h
    g -->|No| i
    h --> j
    i --> j
```

Exact relational queries and trusted relationships for structured data; exact document/metadata lookup and scoped PostgreSQL full-text for unstructured data. pgvector/hybrid search only if evaluated retrieval failures justify it. No separate vector DB, GraphRAG or fine-tuning baseline. Apply scope before retrieval and preserve references. Typed, versioned Python check functions receive approved obligation version + context + evaluation timestamp + check version. Validate applicability/due, sufficient evidence, currency/UOM, allocations, rounding, exclusions, prior billing, returns and existing controls. Output expected/observed, outcome, variance, currency, evidence references, control status, review requirement. Keep each historical evaluation. CHK-01: (2500−2400)×1000 = INR 100,000 potential; PO matching passed, applicability must be validated. Configurable parameters, not arbitrary executable rules. Fifteen P0 candidates remain provisional; three anchor workflows first.

## Bounded AI and model access
```mermaid
flowchart TD
    a["Discrepancy + investigation objective"]
    b["LLM selects permitted operation"]
    c["Validate scope, parameters and budget"]
    d["Authorized retrieval / deterministic check"]
    e["Evidence and calculated result"]
    f{"More evidence needed<br/>and budget available?"}
    g["Supported conclusion"]
    h["Unresolved / escalate"]
    i["Persist investigation and update finding"]
    a --> b
    b --> c
    c -->|Allowed| d
    c -->|Denied / failure| h
    d --> e
    e --> f
    f -->|Yes| b
    f -->|Sufficient| g
    f -->|Blocked / exhausted| h
    g --> i
    h --> i
```

Reusable investigator with domain-specific context and scoped tools: get_contract_terms, get_purchase_order_context, get_quality_evidence, get_service_evidence, search_supporting_documents, get_financial_controls, get_existing_claims, run_verification, request_review. No unrestricted SQL, source writes, financial approvals or external communications. Application derives scope from trusted context; validates tool calls, evidence and outputs; logs observable operations. Proposed max eight tool calls, 60s target, bounded retries and explicit unresolved escalation. Direct SDK/local endpoint controlled loop initially; Agents SDK if access/benefit confirmed, LangGraph for complex resumable AI workflows only if needed; no multi-agent teams. n8n optional for local experiments; not core runtime; licensing requires confirmation before commercial embedding. Business workflow is application state; background processing is job queue; AI orchestration is bounded tool selection.

Model selection revised: no new paid inference or subscription assumed. Benchmark a usable local model endpoint or existing explicitly eligible no-additional-cost access; GPT-5.4 mini and Gemini 3.5 Flash-Lite only conditional comparison candidates if access/terms verified. Consumer subscription does not imply API access. Local model hardware, tool calls, structured outputs, latency, license and accuracy unknown; free quota/data terms unknown. Use synthetic/public inputs only; never silently switch to paid endpoint. Small provider abstraction; implement one usable adapter first. ~20–30 labeled contracts and full investigation cases: price, dates, amendment, replacement, rebate, tool selection, grounded answers, uncertainty, injection and latency/usage. If no viable model route, continue deterministic development but do not claim AI capability; reduce scope or seek alignment.

Service anchor: 880 billed × INR 500, 848 initially supported → INR 16,000 potential; +16 approved substitute hours → INR 8,000; +8 approved offsite hours → INR 4,000; existing verified applied INR 4,000 adjustment → zero remainder. Nonfinancial obligations separate. Existing adjustment not SCC recovery.

## Jobs, monitoring and simulation
```mermaid
flowchart TD
    a["API / ingestion / schedule"]
    b["Persist job and context"]
    c["Worker claims lease"]
    d["Execute bounded task"]
    e{"Result committed?"}
    f["Completed"]
    g["Transient failure / expired lease"]
    h{"Retry budget available?"}
    i["Failed / authorized retry"]
    a --> b
    b --> c
    c --> d
    d --> e
    e -->|Yes| f
    e -->|No| g
    g --> h
    h -->|Yes: retry| b
    h -->|No| i
```

```mermaid
flowchart TD
    a["Source record change"]
    b["Deadline / scheduled / manual request"]
    c["Persist evidence version and job"]
    d["Resolve affected contexts"]
    e["Run applicable checks"]
    f{"Outcome changed?"}
    g["Record evaluation history"]
    h["Update existing finding / obligation"]
    i["Alert and refresh dashboard"]
    a --> c
    b --> c
    c --> d
    d --> e
    e --> f
    f -->|No| g
    f -->|Yes| h
    h --> i
```

```mermaid
flowchart TD
    a["Scenario definition and clock"]
    b["Synthetic source generator / runner"]
    c["Mock ERP · CLM · QMS · EAM · WFM"]
    d["Mock source API<br/>read-only to SCC"]
    e["SCC ingestion and monitoring"]
    f["Verification and findings"]
    g["Expected outcomes<br/>test harness only"]
    h["Compare observed vs expected"]
    a --> b
    b --> c
    c --> d
    d --> e
    e --> f
    a -->|Independent truth| g
    f --> h
    g --> h
```

Persistent PostgreSQL jobs initially: type/context/status/schedule/attempts/lease/idempotency/failure. Atomic claim (e.g. SKIP LOCKED), leases, bounded retry, expired-lease recovery and duplicate-safe persistence. Persist evidence + job atomically where possible. At-least-once execution assumption; no duplicate economic effect. If custom queue reliability too costly, adopt proven local task queue (Celery + broker alternative); in-process FastAPI background tasks insufficient for durable core work. Worker jobs: source import, document process, extraction, evaluation, investigation, deadline, fulfillment, alerts. Four modes: historical, change-triggered, scheduled, on-demand. Affected contexts only; no Kafka/real-time streaming requirement. Source failure is not breach; repeated events do not duplicate findings. Alert acknowledgement ≠ resolution.

One lightweight mock API exposes ERP, CLM, QMS, EAM, workforce and documents. Source simulator modifies only synthetic records and controlled time; no direct finding manipulation. Cursor-based change access. Example endpoints /mock-erp/purchase-orders, /mock-erp/invoices, /mock-qms/inspections, /mock-eam/work-orders, /mock-workforce/timesheets, /mock-clm/contracts. Test oracle isolated from runtime. Reset restores reproducible state. Goods scenario (accepted-only billing, INR 2500): 15 Dec 1000 received, 16 Dec 950 accepted/50 rejected valid notice, 18 Dec invoice → INR 125k potential, 20 Dec 20 accepted replacements → INR 75k, 27 Dec potential overdue after 26 Dec deadline, 29 Dec all replacements accepted → zero quantity difference; historical lateness retained. Rebate anchor: eligible INR 25m × 2% = INR 500k, prior settlement INR 300k, INR 200k potential outstanding; review due date/open claims/disputes.

## Security, audit and local operation
```mermaid
flowchart TD
    a["Documents / source responses"]
    b["Model output"]
    c["Authenticated user"]
    v["Validate input and evidence"]
    s["Scope and tool permission checks"]
    p["Enforce business policy and state guards"]
    r["Verification / authorized workflow"]
    d["Protected state and audit history"]
    x["Reject / escalate"]
    a --> v
    b --> v
    c --> s
    v --> s
    s -->|Allowed| p
    s -->|Denied| x
    p -->|Valid| r
    p -->|Invalid| x
    r --> d
```

Local loopback/private network, mature auth, operation-level RBAC and delegated approvals, restricted source/AI tools, safe upload and parsing, protected credentials, dependency locks/scans, redacted logs, synthetic/public data. No public deployment. Prompt injection in supplier documents is content only. Validate model output and cited source records. Administrator has no automatic financial authority. Audit evidence version/source, clause, approved parameters, link basis, check version/inputs/result, model/schema and tool outcomes, actor/reason/time, approval, fulfillment and reopening. Preserve prior history; no hidden model reasoning. Engineering observability: health, structured logs, correlation IDs, job failures, latency and model usage. Persistent local volumes, migration, restart and backup/restore tests; no production HA or regulatory certification claim.

## Implementation and acceptance
- Use available repository-aware coding agent (Antigravity/Codex or alternative) with bounded tasks and AGENTS.md; no new paid tools assumed. Separate AI used to build product from AI in product. Requirements → acceptance criteria → implement → tests → inspect actual behavior → commit; do not trust generated report alone.
- Unit/domain, integration, end-to-end and separate AI evaluation suite. Keep 22 PRD + 12 FD tests. Include compliant, missing evidence, ambiguous applicability, duplicate event, already-controlled issue, authorization, malicious document, reversal, restart and reset. Expected outcomes remain test-only, not source flags.
- Spikes: 01 eligible model + traceable extraction; 02 exact goods/rebate verification; 03 adaptive service investigation; 04 persistent job/restart/dedup. No benchmark performed. Priority: three anchor vertical slices (price amendment, hourly service, retrospective rebate) before full P0 catalog; next acceptance/replacement lifecycle.
- Illustrative target windows: 15–18 Dec foundation/spikes; 19–25 Dec goods; 26 Dec–1 Jan services; 2–8 Jan recovery/monitoring; 9–14 Jan local product integration; 15–18 Jan validation. No effort estimate or delivery guarantee. Reduce scope after spikes if needed.
- Zero incremental paid cloud/subscription spend is target, not guarantee. Local hardware/energy, available licenses, internet and model access unverified. Monitor usage and do not incur charges without authorization. No cloud price or deployment plan. Defer microservices, Kubernetes, Kafka, dedicated vector/graph DB, lakehouse, multi-agent teams, fine-tuning, generic rule builder, full ERP replicas and production execution.

## ADR register (proposed except explicit user scope constraint)
| ID | Selection |
|---|---|
| ADR-01 | Modular monolith |
| ADR-02 | React/TypeScript/Vite |
| ADR-03 | Python/FastAPI |
| ADR-04 | PostgreSQL |
| ADR-05 | Separate mock and SCC databases |
| ADR-06 | Persistent local files |
| ADR-07 | Digital PDF/EML first |
| ADR-08 | Structured AI extraction with authorized review |
| ADR-09 | Metadata/full-text first; pgvector conditional |
| ADR-10 | Versioned deterministic Python functions |
| ADR-11 | Reusable bounded investigator |
| ADR-12 | Direct SDK/local endpoint; framework conditional |
| ADR-13 | Benchmark accessible zero-incremental-cost model route; provider unselected |
| ADR-14 | Separate persistent worker |
| ADR-15 | PostgreSQL-backed jobs initially |
| ADR-16 | Business changes and schedules |
| ADR-17 | Application-owned persistent approval transitions |
| ADR-18 | Lightweight logical source simulators |
| ADR-19 (revised) | Local-only execution; no cloud deployment or paid hosting |
| ADR-20 | Domain, integration, E2E and AI evaluations |
| ADR-21 | n8n optional local experiments, not core runtime |
| ADR-22 | Incremental coding-agent workflow |

Open: previous PRD/FD decisions, correlation boundary, precise check rules and allocations, local model access/hardware, capacity, security authority, metric definitions, practitioner validation/differentiation. Phase 07 next: data model and mock systems (source and SCC grains, PK/FK, allocations, synthetic documents, lifecycles, scenario oracle). No implementation or testing claims. Prior conversation consulted official FastAPI, PostgreSQL, pgvector, pypdf, OpenAI/Gemini, Agents SDK, LangGraph, Celery, n8n and Codex documentation; this consolidation has not re-verified current availability, versions or licensing.

## Supplementary workflow diagrams

```mermaid
flowchart TD
    src["Source records<br/>ERP / CLM / QMS / EAM / WFM"]
    ad["Read-only adapters"]
    norm["Prepared evidence<br/>identity, versions, provenance"]
    ctx["Approved terms + correlated context"]
    res["Evaluations · findings · actions · recovery"]
    sim["Scenario runner"]
    src --> ad
    ad --> norm
    norm --> ctx
    ctx --> res
    sim -->|Synthetic changes| src
```

```mermaid
flowchart TD
    a["Initial verification<br/>848 supported hours · INR 16,000 gap"]
    b["Retrieve approved substitutes<br/>+16 verified hours · INR 8,000 gap"]
    c["Retrieve authorized off-site work<br/>+8 verified hours · INR 4,000 gap"]
    d["Check existing financial adjustment<br/>INR 4,000 already applied"]
    e["Financial remainder INR 0<br/>Separate staffing/SLA checks remain"]
    a -->|Evidence tool| b
    b -->|Evidence tool| c
    c -->|Control lookup| d
    d -->|Deterministic recalculation| e
```

```mermaid
flowchart TD
    a["Browser UI<br/>navigation, tables, evidence, review"]
    b["Typed API client<br/>server-state refresh"]
    c["FastAPI route and authentication"]
    d["Application permission and transition checks"]
    e["Shared domain / workflow services"]
    f["SCC persistence"]
    g["Worker job status"]
    a --> b
    b --> c
    c --> d
    d --> e
    e --> f
    e --> g
```

```mermaid
flowchart TD
    a["Agreed requirement"]
    b["Precise rule and acceptance tests"]
    c["Coding agent implements bounded task"]
    d["Execute tests and inspect actual behaviour"]
    e{"Acceptance passed?"}
    f["Correct defect / refine specification"]
    g["Commit verified increment"]
    a --> b
    b --> c
    c --> d
    d --> e
    e -->|No| f
    f --> c
    e -->|Yes| g
```

```mermaid
flowchart TD
    a["Synthetic scenario definition"]
    b["Source data and events"]
    c["Independent expected results"]
    d["SCC normal processing"]
    e["Observed outcomes"]
    f["Compare results"]
    g["Pass / diagnose defect"]
    a --> b
    a --> c
    b --> d
    d --> e
    e --> f
    c --> f
    f --> g
```
