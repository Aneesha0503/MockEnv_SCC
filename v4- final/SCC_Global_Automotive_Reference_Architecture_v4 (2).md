# SCC Global Automotive Reference Architecture v4.0

**Status:** Proposed architecture for design sign-off only. No implementation or live ingestion authorization.

## 1. Product intent
SCC is an integration-first global supplier assurance and contractual compliance platform for a US-headquartered automotive manufacturer. It continuously connects supplier commitments to operational evidence and financial outcomes across geographies, legal entities, sites, suppliers, contracts, goods and services. It is not a replacement ERP, CLM, QMS, EAM or DMS.

## 2. Reference enterprise and scale envelope
- 10,000+ suppliers; baseline synthetic data includes at least three contracts per supplier (30,000+ contracts). The schema permits any number.
- 30+ countries, 50+ buyer legal entities, 200+ operational sites.
- Global supplier groups with multiple legal entities and sites; multi-tier supply chains and subcontractors.
- Goods, services and hybrid scopes; direct/indirect procurement; automotive components, raw materials, logistics, IT, maintenance, utilities, construction, engineering and warranty/aftermarket.
- Multi-currency, multi-language, local calendars, time zones, regional data residency and multiple connector instances.

## 3. Architecture principles
1. Source systems remain systems of record for operational transactions.
2. SCC uses governed APIs, events, webhooks and managed file exchange; no direct database coupling.
3. Canonical identity resolution is explicit, explainable, reviewable and reversible.
4. Contract authority and amendment resolution are temporal and auditable.
5. Goods and services share a common obligation/evidence/assurance framework with typed fulfilment models.
6. AI assists; deterministic versioned rules evaluate financial and contractual conditions.
7. Long-running cases, approvals, supplier responses, SLA clocks and retries are durable workflows.
8. Every finding is reproducible from immutable source/evidence snapshots and versioned rules.

## 4. Logical architecture layers
| Layer | Responsibility | Primary outputs |
|---|---|---|
| Experience & access | Tenant admin, assurance workbench, supplier communications, analytics; RBAC/ABAC | Scoped user experiences and audit |
| Integration control plane | Connector registry, secrets references, health, mapping versions, rate limits | Governed source connections |
| Ingestion & event backbone | Polling/webhooks/files, idempotency, watermarks, retries, replay, DLQ | Immutable source observations |
| Document intelligence | Malware checks, parsing/OCR, language detection, classification, extraction, clause/fact review | Document facts and clause candidates |
| Canonical data & identity | Organisation, supplier, site, contract, item/service, transaction mapping | Canonical entity graph |
| Contract knowledge | Contract versions, parties, scopes, amendments, authority, obligation resolution | Effective contractual position |
| Evidence & assurance | Evidence graph, applicability, deterministic rules, calculations, finding generation | Explainable compliance outcomes |
| Case & communication | Investigations, tasks, approvals, supplier requests, corrective action, recovery | Resolved exceptions and actions |
| Continuous monitoring | Change events, impact fan-out, expiry/renewal/deadline clocks | Alerts and proactive cases |
| Analytics & governance | KPIs, scorecards, spend, lineage, audit, retention | Trusted reporting |

## 5. Source system strategy
ApexERP, ApexDMS, ApexQMS and ApexMail are fictional PoC source providers. They are not prescribed customer products. A deployment can connect several instances and versions of ERP, CLM, QMS, EAM/CMMS, procurement, finance, trade, risk, DMS and email platforms. Every connector implements a versioned contract: authentication, pagination, delta/watermark, idempotency, source identity, schema version, event semantics, retry/rate-limit behaviour, deletion/tombstone, health and reconciliation.

**Apex reference responsibilities:** ApexERP (supplier/procurement/GRN/service entry/invoice/credit/payment); ApexDMS (contracts/amendments/signed docs/specifications/certificates); ApexQMS (inspection/NCR/CAPA/certificates/warranty quality); ApexMail (supplier threads/notices/acknowledgements/attachments). Optional source adapters should cover EAM/CMMS, trade, sanctions and FX providers rather than pretending those records originate in the four synthetic systems.

## 6. Data ownership boundary
| Data | System of record / owner | SCC responsibility |
|---|---|---|
| PO, GRN, invoice, payment, work order, inspection | Customer source application | Ingest immutable identity/version and normalized projection |
| Original contract and signed files | Customer CLM/DMS | Store secured reference/copy as permitted; classify and extract |
| Supplier/site master | Customer ERP/MDM/vendor master | Canonical identity resolution and cross-source mapping |
| Canonical obligation, evidence graph, rule result | SCC | Own, version, audit and explain |
| Case, approval, supplier communication workflow | SCC, with source updates only via approved connector action | Orchestrate and retain action lineage |
| FX/tariff/sanctions reference | Licensed/approved external provider or customer source | Preserve provider/version/date and calculation lineage |

## 7. Runtime flow
1. Connector receives source event or scheduled delta.
2. Ingestion job validates tenant/source scope, idempotency, schema version and payload hash.
3. Raw source observation is persisted with source identity, version, watermark and provenance.
4. Document assets pass malware/type checks, extraction and human review as required.
5. Canonical identity mapping links supplier, site, contract, item/service, PO, invoice, asset and document. Ambiguous matches enter review queue.
6. Contract resolver determines enforceable contract position at event/evaluation time.
7. Obligation applicability is instantiated for relevant supplier/site/PO/receipt/invoice/work order/service period.
8. Evidence requirements are collected and assessed for authenticity, completeness, freshness and conflict.
9. Deterministic rules calculate outcome and produce reproducible evaluation records.
10. Findings are grouped into cases; SLA, approval, communication and recovery workflows execute under policy.
11. Monitoring evaluates future changes, deadlines, expiries and risk signals; analytics consume governed facts with lineage.

## 8. Deployment and technology-neutral logical topology
- Multi-tenant SaaS control plane; regional data-plane deployment or dedicated isolation tier where residency/security requires it.
- API gateway and connector workers separated from core application services.
- Durable event/queue layer with outbox/inbox, idempotency, retries, dead-letter and replay.
- PostgreSQL for transactional canonical/assurance metadata; object storage for original files and large artifacts; search index for full-text; vector index only where justified by retrieval use cases.
- Workflow orchestration engine for long-running cases, timers, approvals and recovery.
- Central observability: logs, metrics, traces, audit and connector-level health.
- No commitment to sharding/partitioning before representative workload benchmarks.

## 9. Cross-cutting controls
Tenant-aware composite FKs; RLS ENABLE+FORCE; transaction-scoped tenant context; least-privilege runtime roles; separate migration owner; secrets vault; encryption in transit/at rest; document classification; data residency; regional processing controls; legal holds and retention; supplier-contact privacy; audit; source data minimisation; human approval for high-impact decisions; model-provider governance and redaction.

## 10. Design-time non-functional targets to validate
- Idempotent ingestion and replay without duplicate business effects.
- Per-connector backpressure, rate limiting and failure isolation.
- Explicit freshness/watermark indicators on dashboards and evaluations.
- Reproducible historical evaluation using contract/rule/FX/tariff/evidence versions.
- Regional data processing and tenant isolation tests.
- Availability, RPO/RTO, latency and throughput targets to be set with the customer; do not invent SLAs before discovery.

## 11. Decisions requiring stakeholder sign-off
1. Shared DB/RLS vs regional database-per-tenant or hybrid isolation tiers.
2. Supplier identity and duplicate-resolution policy per jurisdiction.
3. Contract precedence, signatory authority, amendment activation and partial change resolution.
4. Canonical goods/service line taxonomy and hybrid deliverable representation.
5. Data residency, encryption key ownership, retention and legal-hold policy.
6. Approved trade, FX, sanctions and adverse-media providers/licensing.
7. AI provider, regional processing, retention, redaction and review thresholds.
8. Source event ordering, deletion/tombstone and reconciliation contract.
9. Analytics grain and financial reconciliation policy.
10. Customer-specific KPI, tolerance, escalation and approval matrices.

## 12. Recommended architecture sign-off gates
A. Business capability/domain boundary sign-off.
B. Global organisation and supplier model sign-off.
C. Contract party/scope/line/amendment/authority sign-off.
D. Scenario walkthrough and evidence lineage sign-off.
E. Security, residency, retention and integration governance sign-off.
F. Logical schema v4 sign-off.
G. Physical data model/DDL and disposable-database validation.
H. Only after separate approval: development and controlled synthetic integration. Live ingestion remains disabled until explicit authorization.
