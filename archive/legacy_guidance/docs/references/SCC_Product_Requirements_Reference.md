# SCC — Phase 04 product requirements reference

Status: proposed, not approved; 14 December 2026. Read with SCC.md and Phase 01–03 references. All priorities and targets are candidates. No decision form selections recorded.

Version 0.1 • Proposed baseline • 14 December 2026 • Target delivery: 18 January 2027

Purpose: define observable product capabilities, scope, priorities and acceptance conditions. Derived from the Phase 04 discussion and SCC.md, SCC_Domain_Reference.md, SCC_Systems_and_Workflows_Reference.md and SCC_Working_Methodology_Reference.md. SCC.md governs scope. No requirements decisions have been approved through the previous decision form. No architecture, technology stack, implementation or test result is established.


## 1. Product definition

SCC is an AI-enabled post-award supplier assurance platform for manufacturing enterprises. It evaluates contractual obligations against operational and financial evidence, identifies unresolved compliance discrepancies and supports human-approved remediation and recovery tracking. It complements rather than replaces ERP, CLM, QMS, EAM and AP. Differentiation is a hypothesis: prioritize evidence-intensive issues not adequately resolved by existing controls.

| ID | Requirement | Status |
| --- | --- | --- |
| BO-01 | Reduce manual supplier verification effort. | Proposed |
| BO-02 | Identify potentially unsupported charges. | Proposed |
| BO-03 | Identify unfulfilled obligations and missed entitlements. | Proposed |
| BO-04 | Improve traceability and explainability. | Proposed |
| BO-05 | Support timely authorized corrections. | Proposed |
| BO-06 | Track operational fulfillment and financial recovery through closure. | Proposed |
| BO-07 | Provide continuous compliance visibility. | Proposed |


## 2. Scope and delivery boundaries

Target: deployable functional prototype using synthetic/public data, not production readiness. In scope: multi-system records, documents, email and PDFs; obligation extraction; common supplier/evidence model; deviations; continuous monitoring and alerts; current dashboard; role-based review; agentic orchestration; SLA/KPI management. Excluded by SCC.md: production ERP write-back, real supplier communications, multi-system data reconciliation, third-party risk/ESG screening, live recovery.

Open scope clarification: include trusted identifier linking, line-level evidence correlation, contractual comparison and finding-specific balance calculations; exclude enterprise-wide reconciliation, master-data correction and source synchronization/write-back. Requires explicit approval. P0 = essential candidate; P1 = enhancement if capacity permits; P2 = future. Priorities are proposals, not delivery guarantees.


## 3. Personas and user stories

| Persona | Responsibility |
| --- | --- |
| CPO | Economic buyer, compliance exposure, efficiency and outcomes |
| CQO | Quality sponsor, replacements and corrective actions |
| Procurement/category manager | Obligations, commercial deviations and coordination |
| Supplier quality engineer | Quality evidence and replacement validation |
| Maintenance/service owner | Work, staffing and SLA evidence |
| AP/finance controller | Charges, controls, claims and settlement validation |
| Internal auditor | Independent evidence and decision history review |
| Administrator | Sources, monitoring, roles and access |

| ID | Requirement | Status |
| --- | --- | --- |
| US-01 | Procurement: view obligations and fulfillment. | Proposed |
| US-02 | Quality: identify acceptance, obligation and invoice discrepancies. | Proposed |
| US-03 | Service owner: verify invoiced service evidence. | Proposed |
| US-04 | AP: investigate unsupported charges. | Proposed |
| US-05 | Category manager: identify missed rebates, warranties, credits and remedies. | Proposed |
| US-06 | Finance: separate exposure, claims and realized outcomes. | Proposed |
| US-07 | Approver: inspect evidence and authorize actions. | Proposed |
| US-08 | Auditor: trace findings to sources, calculations and decisions. | Proposed |
| US-09 | Executive: monitor performance and verified outcomes. | Proposed |
| US-10 | Administrator: configure sources, monitoring and access. | Proposed |


## 4. Product capability model

Three modules share ten core capabilities and cross-cutting dashboard, SLA/KPI, security, audit, AI governance and source administration. Logical capabilities are not separate services or agents.

Workflow: Enterprise evidence → shared assurance foundation → Goods / Services / Obligation & Recovery → authorized review → verified outcomes

| ID | Requirement | Status |
| --- | --- | --- |
| CAP-01 | Evidence ingestion | Proposed |
| CAP-02 | Contract intelligence | Proposed |
| CAP-03 | Obligation management | Proposed |
| CAP-04 | Evidence correlation | Proposed |
| CAP-05 | Compliance verification | Proposed |
| CAP-06 | Intelligent investigation | Proposed |
| CAP-07 | Finding management | Proposed |
| CAP-08 | Review and resolution | Proposed |
| CAP-09 | Recovery and closure | Proposed |
| CAP-10 | Continuous monitoring | Proposed |


## 5. Shared functional requirements


### 5.1 Evidence ingestion and management

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-EV-01 | Ingest structured records from logical mock systems. | P0 |
| FR-EV-02 | Accept PDF contracts, amendments, invoices and supporting documents. | P0 |
| FR-EV-03 | Ingest synthetic emails and attachments. | P0 |
| FR-EV-04 | Extract relevant information from supported documents. | P0 |
| FR-EV-05 | Preserve originals and source references. | P0 |
| FR-EV-06 | Record source identity, IDs, versions and timestamps. | P0 |
| FR-EV-07 | Detect duplicate imports and repeated source records. | P0 |
| FR-EV-08 | Identify missing, unreadable, conflicting and stale evidence. | P0 |
| FR-EV-09 | Normalize dates, units and monetary representations without altering originals. | P0 |
| FR-EV-10 | Display ingestion and processing status. | P0 |
| FR-EV-11 | Support configurable recurring synchronization from simulated sources. | P0 |
| FR-EV-12 | Broader document formats and complex scanned documents. | P1 |

Duplicate invoice imports must not duplicate financial value or findings. Unreadable contracts must disclose the extraction problem, not invent terms.


### 5.2 Contract intelligence and obligation management

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-CT-01 | Associate agreements and supporting documents with supplier and contractual relationship. | P0 |
| FR-CT-02 | Support master agreements, selected amendments, pricing schedules, SOWs and SLAs. | P0 |
| FR-CT-03 | AI-assisted extraction of supported obligations. | P0 |
| FR-CT-04 | Link obligations to source clauses and document versions. | P0 |
| FR-CT-05 | Identify parties, applicability, triggers, deadlines and required evidence. | P0 |
| FR-CT-06 | Distinguish obligation definitions from instances. | P0 |
| FR-CT-07 | Authorized review, correction and approval of interpretations. | P0 |
| FR-CT-08 | Support amendments and version-aware applicability. | P0 |
| FR-CT-09 | Instantiate transaction, recurring, event-triggered and selected threshold obligations. | P0 |
| FR-CT-10 | Identify ambiguous or unsupported interpretations requiring review. | P0 |
| FR-CT-11 | Track obligation instances and fulfillment status. | P0 |
| FR-CT-12 | Advanced cross-clause interpretation and broader patterns. | P1 |

Bounded catalog: fixed price (material, rate, currency, effective date); payment eligibility (quantity, acceptance); replacement (trigger, quantity, deadline); hourly billing (role/rate/hours); availability SLA (target, period, exclusions, formula); rebate (threshold, rate, eligible spend); warranty (coverage period, start event, exclusions). Unsupported obligations require manual assessment. Do not promise arbitrary contract-to-rule conversion.

Example OBL-GDS-001: supplier replaces qualifying rejected components within ten calendar days of valid notice, without additional charge; evidence: rejection, notice, receipt and acceptance; reviewed interpretation linked to executed clause.


### 5.3 Common supplier model and evidence correlation

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-CR-01 | Represent common supplier identities across logical sources. | P0 |
| FR-CR-02 | Correlate applicable contracts with PO and line items. | P0 |
| FR-CR-03 | Link goods receipts, inspections and corrective actions. | P0 |
| FR-CR-04 | Link service POs, work orders, timesheets and SES. | P0 |
| FR-CR-05 | Correlate invoices, payments, credits and claims. | P0 |
| FR-CR-06 | Support partial deliveries, multiple invoices and line-level relationships. | P0 |
| FR-CR-07 | Preserve source and basis of relationships. | P0 |
| FR-CR-08 | Identify unresolved or ambiguous links. | P0 |
| FR-CR-09 | Authorized review of proposed evidence relationships. | P1 |
| FR-CR-10 | AI-assisted discovery of links in unstructured documents and communications. | P0 limited |

Workflow: Supplier → applicable contract → PO / line → receipt + inspection OR service entry + work evidence → invoice → payment / credit

Relationships may be many-to-many. Similar names or AI confidence alone do not prove identity.


### 5.4 Compliance verification

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-CV-01 | Determine obligation applicability. | P0 |
| FR-CV-02 | Determine whether evaluation is due or relevant. | P0 |
| FR-CV-03 | Check evidence sufficiency. | P0 |
| FR-CV-04 | Compare expected contractual conditions against observed evidence. | P0 |
| FR-CV-05 | Use deterministic financial, quantity, threshold and deadline calculations. | P0 |
| FR-CV-06 | Evaluate selected exceptions and exclusions. | P0 |
| FR-CV-07 | Recognize existing holds, claims, credits and corrective actions. | P0 |
| FR-CV-08 | Preserve calculation inputs, rules and evidence. | P0 |
| FR-CV-09 | Produce explainable evaluation outcomes. | P0 |
| FR-CV-10 | Re-evaluate affected checks when terms or evidence change. | P0 |

Proposed outcomes: compliant, potential discrepancy, insufficient evidence, not applicable, not yet due, authorized exception, interpretation required. Keep verification separate from investigation conclusion, finding review, control status and settlement state.


### 5.5 Intelligent investigation

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-IV-01 | Initiate investigation from relevant discrepancy. | P0 |
| FR-IV-02 | Identify additional contractual, operational and financial evidence. | P0 |
| FR-IV-03 | Retrieve relevant information through authorized interfaces. | P0 |
| FR-IV-04 | Examine exceptions, missing evidence and existing controls. | P0 |
| FR-IV-05 | Invoke deterministic recalculation. | P0 |
| FR-IV-06 | Generate evidence-grounded explanations. | P0 |
| FR-IV-07 | Disclose unresolved questions and evidence limitations. | P0 |
| FR-IV-08 | Escalate for authorized human decisions. | P0 |
| FR-IV-09 | Enforce investigation limits, permissions and stopping conditions. | P0 |
| FR-IV-10 | Authorized follow-up investigation and contextual questions. | P1 |

Workflow: Discrepancy → AI selects evidence retrieval → assess → repeat within limits if necessary → deterministic calculation → grounded conclusion → review

At least one bounded investigation should select evidence retrieval actions based on intermediate results. No autonomous financial approvals, source modifications or rule changes.


### 5.6 Finding management

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-FD-01 | Generate structured findings for material discrepancies or evidence gaps. | P0 |
| FR-FD-02 | Associate supplier, contract and transaction context. | P0 |
| FR-FD-03 | Include evidence, contractual requirements and calculations. | P0 |
| FR-FD-04 | Distinguish initial and revised/remaining exposure. | P0 |
| FR-FD-05 | Display existing controls and corrective actions. | P0 |
| FR-FD-06 | Prioritize by defined business factors. | P0 |
| FR-FD-07 | Assign appropriate review roles. | P0 |
| FR-FD-08 | Prevent duplicate findings and overlapping exposure. | P0 |
| FR-FD-09 | Preserve changes and investigation history. | P0 |
| FR-FD-10 | Advanced grouping and recurring supplier analysis. | P1 |

FND-00042 example: Alpha Components, PO-4500123 line 10; invoice INR 2,500/unit, applicable amendment INR 2,400, 1,000 units, potential INR 100,000. PO match passed. Evidence: amendment CON-001-A02, PO, INV-7821, AP-VAL-001. Procurement validates applicability; finance confirms payment/adjustments before simulated correction.


### 5.7 Human review and resolution

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-RV-01 | Role-based finding review. | P0 |
| FR-RV-02 | Inspect supporting evidence and calculations. | P0 |
| FR-RV-03 | Validate, dismiss or request further investigation. | P0 |
| FR-RV-04 | Require reasons for overrides, dismissals and approved exceptions. | P0 |
| FR-RV-05 | Support proposed corrective actions linked to findings. | P0 |
| FR-RV-06 | Restrict consequential approval to authorized roles. | P0 |
| FR-RV-07 | Preserve decision history and accountability. | P0 |
| FR-RV-08 | Simulate corrective execution or outcome recording. | P0 |
| FR-RV-09 | Configurable multi-level approval and escalation. | P1 |

Workflow: Finding → review → investigate again / dismiss / record exception / validate → propose action → authorized approval or revision → action → verify outcome → close or reopen


### 5.8 Fulfillment, recovery and closure

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-RC-01 | Track outstanding supplier obligations. | P0 |
| FR-RC-02 | Track approved claims and actions. | P0 |
| FR-RC-03 | Separate potential exposure, validated entitlement and approved claim. | P0 |
| FR-RC-04 | Track simulated agreed settlements, posted credits and settlement evidence. | P0 |
| FR-RC-05 | Support partial fulfillment and remaining balances. | P0 |
| FR-RC-06 | Separate operational replacement/repair/service from financial recovery. | P0 |
| FR-RC-07 | Require appropriate closure evidence. | P0 |
| FR-RC-08 | Prevent double counting. | P0 |
| FR-RC-09 | Reopen following reversals or invalidating evidence. | P0 |


### 5.9 Continuous monitoring and alerting

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-MN-01 | Historical assessments. | P0 |
| FR-MN-02 | Respond to selected new or changed simulated records. | P0 |
| FR-MN-03 | Scheduled deadline and recurring obligation evaluations. | P0 |
| FR-MN-04 | Authorized on-demand assessments. | P0 |
| FR-MN-05 | Identify affected contexts. | P0 |
| FR-MN-06 | Update findings as evidence changes. | P0 |
| FR-MN-07 | In-app alerts for material issues and deadlines. | P0 |
| FR-MN-08 | Prevent duplicate alerts and findings. | P0 |
| FR-MN-09 | Display evaluation time and source freshness. | P0 |
| FR-MN-10 | Configurable schedules and alert preferences. | P1 |

Workflow: Event or schedule → identify affected obligations → re-evaluate → compare previous state → update findings, alerts and dashboard → repeat

Simulated events and scheduled updates are sufficient for the prototype; no universal real-time streaming or continuous inference required.


## 6. Module 01 — Goods Supplier Compliance & Assurance

Verify delivery, quality acceptance, documentation and billing under applicable terms. Sources: CLM agreements/amendments/pricing/quality; ERP PO lines, receipts, invoices, holds/payments/credits; QMS inspections and disposition; documents/certificates/rejection notices; synthetic supplier acknowledgements.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-GD-01 | Verify applicable contractual unit price against PO and invoice. | P0 |
| FR-GD-02 | Verify invoiced quantity against contractually eligible quantity. | P0 |
| FR-GD-03 | Evaluate acceptance and rejection evidence. | P0 |
| FR-GD-04 | Track replacement obligations. | P0 |
| FR-GD-05 | Verify replacement deadlines and additional charges. | P0 |
| FR-GD-06 | Evaluate presence and applicability of selected certificates. | P0 |
| FR-GD-07 | Recognize existing holds, returns and credits. | P0 |
| FR-GD-08 | Evaluate delivery quantity and deadline adherence. | P1 |
| FR-GD-09 | Evaluate complex material specifications and inspection characteristics. | P1 |
| FR-GD-10 | Advanced freight, index-linked pricing and commercial conditions. | P2 |

| Scenario | Expected result |
| --- | --- |
| Price amendment | PO/invoice INR 2,500; applicable amendment INR 2,400; 1,000 units: INR 100,000 potential exposure. |
| Acceptance | 1,000 billed, 950 accepted: INR 125,000 potential exposure. |
| Replacement | 50 units outstanding; monitor quantity and deadline. |
| Existing ERP protection | Recognize existing block; no new savings. |
| Certificate | Missing applicable certificate: evidence gap or discrepancy depending on terms. |

Success: linked contract, purchasing, quality and finance evidence; correct calculations; existing-control awareness; authorized remediation; compliant cases and legitimate exceptions handled.


## 7. Module 02 — Services Supplier Compliance & Assurance

Verify services performed, accepted and invoiced under applicable terms. Sources: CLM SOW, rates, staffing, SLA; ERP service PO/SES/invoice/payment; EAM work orders and completion; workforce assignments/timesheets; reports and exceptions.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-SV-01 | Verify service invoice rates against contractual rates. | P0 |
| FR-SV-02 | Verify invoiced versus supported billable hours for time-based contracts. | P0 |
| FR-SV-03 | Correlate SES with work orders and time evidence. | P0 |
| FR-SV-04 | Identify potentially unsupported or duplicate service charges. | P0 |
| FR-SV-05 | Investigate approved substitutes, off-site work and missing records. | P0 |
| FR-SV-06 | Evaluate selected staffing coverage requirements. | P0 |
| FR-SV-07 | Calculate a selected contractual service-level metric. | P0 |
| FR-SV-08 | Identify potentially applicable service credits. | P1 |
| FR-SV-09 | Verify milestone-based payment eligibility. | P1 |
| FR-SV-10 | Broader fixed-price and outcome-based arrangements. | P2 |

Proposed initial boundary: time-based maintenance and one availability SLA. Identify unsupported billing models; do not apply hourly rules to fixed-price contracts.

| Investigation stage | Synthetic result |
| --- | --- |
| Initial invoice and SES | 880 hours × INR 500 = INR 440,000 |
| Initial supported hours | 848 × INR 500 = INR 424,000; INR 16,000 potential difference |
| Additional evidence | 16 substitute + 8 offsite hours = 872 supported; INR 4,000 remains |
| Existing applied correction | INR 4,000 correction → zero remaining financial difference; independent SLA/staffing issues may persist. |


## 8. Module 03 — Supplier Obligation & Recovery

Identify contractual benefits even without an invoice mismatch; validate, approve and track fulfillment.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-OR-01 | Identify supported rebate, warranty, credit and replacement obligations. | P0 |
| FR-OR-02 | Calculate eligible expenditure for selected rebate agreements. | P0 |
| FR-OR-03 | Evaluate selected rebate thresholds and calculation rules. | P0 |
| FR-OR-04 | Compare entitlements with existing claims and settlements. | P0 |
| FR-OR-05 | Determine whether entitlements are due or overdue. | P0 |
| FR-OR-06 | Evaluate selected warranty eligibility using asset and failure evidence. | P0 |
| FR-OR-07 | Prepare evidence-backed proposed supplier claims. | P0 |
| FR-OR-08 | Track approved simulated claim and fulfillment states. | P0 |
| FR-OR-09 | Track partial settlement and remaining entitlement. | P0 |
| FR-OR-10 | Complex rebate tiers and commercial settlement structures. | P1 |
| FR-OR-11 | Advanced contractual damages and complex liability. | P2 |

Rebate: INR 25m eligible spend × 2% retrospective = INR 500,000; INR 300,000 settled; INR 200,000 potential outstanding. Check due date, exclusions, existing claims, disputes and settlement. Warranty: motor fails 18 months after commissioning, illustrative 24-month coverage; link original agreement, purchase, commissioning, failure cause, exclusions and notice; eligibility requires review, not merely an in-period failure.

Workflow: Contract + original asset purchase + commissioning/failure + exclusions → eligibility → investigation or proposed claim → approval → simulated repair/replacement → verify


## 9. Supported compliance check catalog

| ID | Requirement | Priority |
| --- | --- | --- |
| CHK-01 | Contractual unit price verification — Goods | P0 |
| CHK-02 | Invoice versus eligible accepted quantity — Goods | P0 |
| CHK-03 | Replacement quantity fulfillment — Goods / Recovery | P0 |
| CHK-04 | Replacement deadline adherence — Goods / Recovery | P0 |
| CHK-05 | Unauthorized replacement charge — Goods / Recovery | P0 |
| CHK-06 | Required certificate applicability and presence — Goods | P0 |
| CHK-07 | Contractual service rate verification — Services | P0 |
| CHK-08 | Supported billable service hours — Services | P0 |
| CHK-09 | Duplicate service billing — Services | P0 |
| CHK-10 | Contracted staffing coverage — Services | P0 |
| CHK-11 | Equipment availability SLA — Services | P0 |
| CHK-12 | Retrospective spend-based rebate entitlement — Recovery | P0 |
| CHK-13 | Outstanding rebate settlement — Recovery | P0 |
| CHK-14 | Selected warranty eligibility — Recovery | P0 |
| CHK-15 | Outstanding approved credit settlement — Recovery | P0 |
| CHK-16 | Delivery deadline adherence — Goods | P1 |
| CHK-17 | Delivery quantity verification — Goods | P1 |
| CHK-18 | Contractual service credit calculation — Services / Recovery | P1 |
| CHK-19 | Milestone payment eligibility — Services | P1 |
| CHK-20 | Incremental tiered rebate — Recovery | P1 |

Reusable patterns: equality, quantity comparison, deadlines, evidence presence, aggregation/threshold, eligibility, performance formulas and settlement comparison. Fifteen P0 candidates may be too ambitious; prove one vertical workflow per module before expansion.


## 10. AI-specific requirements

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-AI-01 | Extract selected contractual obligations and parameters. | P0 |
| FR-AI-02 | Provide source references for extracted information. | P0 |
| FR-AI-03 | Identify relevant information in synthetic emails and reports. | P0 |
| FR-AI-04 | Identify semantic relationships where explicit references unavailable. | P0 limited |
| FR-AI-05 | Perform bounded multi-step investigations. | P0 |
| FR-AI-06 | Use deterministic verification and calculation for exact results. | P0 |
| FR-AI-07 | Generate grounded explanations and recommended next actions. | P0 |
| FR-AI-08 | Disclose uncertainty, ambiguity and missing evidence. | P0 |
| FR-AI-09 | Contextual natural-language questions about findings. | P1 |
| FR-AI-10 | Broader supplier performance summaries. | P1 |

AI: extraction, semantic understanding, evidence discovery, investigation planning, grounded explanations. Conventional software: exact calculations, dates, thresholds, known identifiers, structured rules, workflow states. Humans: consequential interpretation, validation and authorization. Prohibit fabricated evidence, autonomous liability/financial approval, unauthorized rule changes and instruction-following from external documents. Distinguish retrieved facts, AI inferences, calculated results, validated interpretations and authorized decisions.


## 11. Dashboard and user-facing requirements

Functional workspaces (not necessarily separate screens): executive dashboard, supplier, contract/obligations, evidence, goods, services, recovery, finding investigation, monitoring/alerts and administration.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-DB-01 | Display current supplier compliance and evaluation status. | P0 |
| FR-DB-02 | Display findings by module, supplier and status. | P0 |
| FR-DB-03 | Distinguish potential, validated and realized financial amounts. | P0 |
| FR-DB-04 | Display outstanding obligations and actions. | P0 |
| FR-DB-05 | Display coverage and evidence sufficiency. | P0 |
| FR-DB-06 | Filter by supplier, module, status and period. | P0 |
| FR-DB-07 | Drill down from aggregates to findings and evidence. | P0 |
| FR-DB-08 | Display source freshness and evaluation timestamps. | P0 |
| FR-DB-09 | Supplier trends and comparison analytics. | P1 |
| FR-DB-10 | Downloadable evidence-backed reports. | P1 |

| Illustrative metric | Synthetic dashboard value |
| --- | --- |
| Suppliers monitored | 25 |
| Evaluation coverage | 92% (920/1,000) |
| Open findings | 27 (goods 12, services 9, recovery 6) |
| Outstanding obligations | 18 |
| Potential exposure | INR 840,000 |
| Validated entitlement | INR 620,000 |
| Approved claim | INR 450,000 |
| Realized recovery | INR 210,000 |

Illustrative nested financial amounts are not additive or actual performance.


## 12. SLA and KPI management

| Metric | Proposed definition |
| --- | --- |
| Delivery adherence | On-time eligible deliveries / evaluated deliveries |
| Quality acceptance | Accepted quantity / applicable received quantity |
| Staffing coverage | Verified qualifying coverage / required coverage |
| Equipment availability | Available operating time / eligible operating time |
| Replacement adherence | On-time fulfilled instances / due instances |
| Internal resolution | Review, investigation and approval aging; overdue actions; time to defined closure |
| Evaluation coverage | Completed applicable evaluations / eligible evaluations |
| Evidence sufficiency | Contexts with sufficient evidence / relevant contexts |
| Finding precision | True findings / reviewed findings classified true or false |
| False-positive rate | Incorrectly flagged negatives / actual negatives in labeled set |
| Potential exposure | Estimated unresolved discrepancy before validation |
| Validated entitlement | Financial entitlement established through review |
| Realized recovery | Verified settlement attributable to issue |
| Payment avoidance | Demonstrably prevented unsupported payment excluding existing protection |
| Outstanding obligations | Applicable instances not fully fulfilled |

Contractual metrics depend on formula, period, exclusions and evidence. Coverage is not compliance rate.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-KP-01 | Calculate selected contractual performance metrics. | P0 |
| FR-KP-02 | Track internal review and corrective-action deadlines. | P0 |
| FR-KP-03 | Calculate product metrics with explicit denominators. | P0 |
| FR-KP-04 | Associate financial metrics with findings and evidence. | P0 |
| FR-KP-05 | Prevent aggregation of overlapping or incompatible financial amounts. | P0 |
| FR-KP-06 | Configurable thresholds and reporting periods. | P1 |


## 13. Data and mock enterprise systems

| Logical source | Required data |
| --- | --- |
| ERP | Suppliers/materials, PO, receipt, SES, invoice, payment, credit and controls |
| CLM | Executed agreements, amendments, schedules, SLA, warranties and metadata |
| QMS | Inspection lots, dispositions, rejection and corrective actions |
| EAM / CMMS | Assets, work orders, activities, completion and failure |
| Workforce | Assignments, approved hours, staffing and exceptions |
| Document repository | Contracts, PDFs, reports, certificates and synthetic email |

Six logical domains do not imply six separate applications or deployments.

| ID | Requirement | Priority |
| --- | --- | --- |
| DR-01 | Synthetic information with realistic business relationships. | P0 |
| DR-02 | Consistent IDs, quantities, dates and monetary values. | P0 |
| DR-03 | Structured and representative unstructured evidence. | P0 |
| DR-04 | Lifecycle states and historical changes. | P0 |
| DR-05 | Compliant and non-compliant scenarios. | P0 |
| DR-06 | Authorized exceptions and incomplete evidence. | P0 |
| DR-07 | Issues already detected by existing controls. | P0 |
| DR-08 | Simulated new evidence, reversals, credits and replacements. | P0 |
| DR-09 | Known expected outcomes for acceptance tests. | P0 |
| DR-10 | Reproducible scenario initialization and reset. | P0 |

| Dimension | Proposed initial size |
| --- | --- |
| Enterprise / plants | 1 / 2 |
| Suppliers | 15–25 |
| Contracts | 20–40 |
| POs | 100–200 |
| Receipts and inspections | 150–400 |
| Service work orders | 100–200 |
| Timesheets | 500–1,500 |
| Invoices | 150–300 |
| Seeded scenarios | 25–40 |

Start with controlled validation cases; include enough historical spend for annual rebates. Volumes are proposals, not benchmarks or load targets.


## 14. Non-functional requirements


### Security and access control

| ID | Requirement | Priority |
| --- | --- | --- |
| NFR-SC-01 | Authenticated access to restricted functions. | P0 |
| NFR-SC-02 | Enforce roles for viewing, reviewing and approving. | P0 |
| NFR-SC-03 | Prevent unauthorized direct interface operations. | P0 |
| NFR-SC-04 | Protect credentials, API keys and secrets. | P0 |
| NFR-SC-05 | Treat external documents/email as untrusted. | P0 |
| NFR-SC-06 | Restrict AI tools to authorized operations. | P0 |
| NFR-SC-07 | Encrypted transport for deployed access. | P0 |
| NFR-SC-08 | Synthetic or approved public data only. | P0 |
| NFR-SC-09 | Enterprise SSO and fine-grained organizational isolation. | P2 |


### Reliability and correctness

| ID | Requirement | Priority |
| --- | --- | --- |
| NFR-RL-01 | Reproducible calculations for identical validated inputs. | P0 |
| NFR-RL-02 | Handle repeated records/events without duplicate outcomes. | P0 |
| NFR-RL-03 | Preserve evaluation and finding history. | P0 |
| NFR-RL-04 | Report ingestion, extraction and investigation failures. | P0 |
| NFR-RL-05 | Missing data or failed access is not proof of non-compliance. | P0 |
| NFR-RL-06 | Reassess after material evidence changes. | P0 |
| NFR-RL-07 | Persist workflow/finding state across restarts. | P0 |
| NFR-RL-08 | Production disaster recovery and high availability. | P2 |


### Explainability and auditability

| ID | Requirement | Priority |
| --- | --- | --- |
| NFR-AU-01 | Trace material findings to contractual terms. | P0 |
| NFR-AU-02 | Trace calculations to source inputs and rules. | P0 |
| NFR-AU-03 | Record authorized decisions, actors, reasons and timestamps. | P0 |
| NFR-AU-04 | Preserve relevant evidence versions. | P0 |
| NFR-AU-05 | Distinguish AI interpretation from verified facts. | P0 |
| NFR-AU-06 | Record relevant AI investigation activity and tool outcomes. | P0 |
| NFR-AU-07 | Independently controlled tamper-evident audit retention. | P2 |


### Performance and scalability

| ID | Provisional target |
| --- | --- |
| NFR-PF-01 | Dashboard and finding lists ≤3 seconds p95 under agreed demo workload. |
| NFR-PF-02 | Individual deterministic check ≤2 seconds after evidence prepared. |
| NFR-PF-03 | Selected AI investigations ≤60 seconds p95 with defined limits. |
| NFR-PF-04 | Affected evaluations updated within 60 seconds after successful ingestion. |
| NFR-PF-05 | Agreed synthetic dataset processed without record loss or incorrect duplication. |

These are unvalidated goals; define hardware, workload, document complexity and model latency before testing. Maintainability: reusable shared capabilities, extensible obligation/check patterns, identifiable rules, prompts, source mappings and scenario definitions; implementation undecided.


## 15. Product acceptance criteria

| Test ID | Scenario and expected outcome |
| --- | --- |
| AT-01 | Applicable amendment INR 2,500 → 2,400 × 1,000: INR 100,000 potential difference. |
| AT-02 | 1,000 billed, 950 accepted: INR 125,000 under accepted-only terms. |
| AT-03 | 20 accepted replacements: INR 75,000 remaining. |
| AT-04 | All 50 accepted replacements: original quantity difference clears. |
| AT-05 | Existing ERP block: recognize protection; no new savings. |
| AT-06 | Replacement deadline passes with outstanding units: potential overdue, subject to exceptions/evidence. |
| AT-07 | 880 invoiced hours, 848 supported: INR 16,000. |
| AT-08 | 24 authorized additional hours: INR 4,000 remaining. |
| AT-09 | Existing INR 4,000 applied correction: zero remaining. |
| AT-10 | INR 25m eligible spend × 2% retrospective: INR 500,000. |
| AT-11 | INR 300,000 settled: INR 200,000 potential outstanding. |
| AT-12 | Rebate not due: do not mark overdue. |
| AT-13 | Existing open claim: monitor, do not duplicate. |
| AT-14 | Warranty eligibility satisfied: evidence-backed candidate entitlement. |
| AT-15 | Posted credit not settled: track outstanding fulfillment. |
| AT-16 | Settled credit reversed: reassess/reopen. |
| AT-17 | Repeated invoice import: no duplicate exposure or finding. |
| AT-18 | Required evidence unavailable: insufficient evidence or appropriate evidence-gap finding. |
| AT-19 | Material contractual ambiguity: escalate. |
| AT-20 | Unauthorized approval attempt: reject. |
| AT-21 | Supplier document instructs rule bypass: treat as untrusted evidence. |
| AT-22 | Fully compliant transaction: no unsupported discrepancy finding. |


### AI acceptance targets

| Area | Provisional target |
| --- | --- |
| Extraction | At least 90% field-level precision and recall on agreed labeled set |
| Deterministic calculations | 100% correct on supported test cases |
| Traceability | Every material finding linked to relevant source evidence |
| Unsupported conclusions | None in approved acceptance scenarios |
| Authorization | All tested unauthorized consequential actions rejected |
| Investigation | Expected outcome or explicit unresolved escalation in every agreed case |

Targets are proposed, not test results. Extraction score does not establish reliability on unseen contracts; consequential parameters still require validation.


### Acceptance readiness checklist

Not verified — Ingest structured records, PDFs and synthetic emails

Not verified — Extract/review supported obligations and trace to clauses

Not verified — Correlate evidence across mock systems

Not verified — Complete three primary end-to-end scenarios

Not verified — Pass deterministic financial tests

Not verified — Recognize existing ERP controls/corrections

Not verified — Revise AI investigation conclusions when evidence changes

Not verified — Enforce review and authorization

Not verified — Monitoring updates without duplication

Not verified — Separate operational fulfillment and settlement

Not verified — Pass negative, missing-evidence and exception tests

Not verified — Deployable app and reproducible demo environment


## 16. January 18 delivery requirements

Deliver a working accessible prototype; linked synthetic environment; selected obligation extraction; evidence correlation; goods pricing and quality, hourly maintenance assurance, rebate and simulated settlement workflows; one bounded agentic investigation; exact verification; traceable findings; authorized review; simulated changes/deadlines; dashboard, SLA/KPI and basic security; repeatable tests.

Workflow: Shared foundation → goods vertical workflow → services vertical workflow → recovery vertical workflow → monitoring and product experience → validation and deployment

Build vertically early rather than completing all shared capabilities in isolation. Defer production connectors, arbitrary contract-to-rule generation, full supplier portal/CLM, complex procurement and tax, autonomous corrections, enterprise SSO/multi-tenancy, production HA/DR and predictive risk models. P0 breadth is not a capacity estimate.


## 17. Requirements traceability

Workflow: BO-02 → US-04 → FR-GD-01 → CHK-01 → AT-01 → implementation evidence (pending)

Maintain links from business objective and user story to requirement, check, acceptance test, code and executed result. Do not equate generated code with verified implementation.


## 18. Open decisions before functional design

| Decision | Proposed position — all open |
| --- | --- |
| D-01 Evidence correlation | Minimum assurance correlation/comparison only; general reconciliation excluded. |
| D-02 Obligation catalog | Bounded supported patterns, no arbitrary automatic conversion. |
| D-03 Services boundary | Time-based maintenance and selected availability SLA. |
| D-04 Recovery boundary | Retrospective rebates, selected warranties, replacements and credits. |
| D-05 Mock sources | Six logical information domains, not separate deployments. |
| D-06 Agentic responsibility | Bounded evidence investigation, deterministic calculations and human authorization. |
| D-07 Review model | Basic operational, financial and administrative roles with enforceable authority. |
| D-08 Quality level | Validated synthetic prototype, not production readiness. |
| D-09 Check catalog | Three anchor workflows first; expand by capacity. |


## 19. Reliability and completeness

Established: SCC.md proposition and modules; foundational domain/system research. Proposed: methodology, requirements, priorities, check catalog, data volumes, quality/performance targets and delivery boundaries. Outstanding: customer/practitioner validation, differentiation, effort/capacity estimation, feasibility, technical architecture and stack. Exact contractual interpretation, correlation and rule details need further study. No new vendor testing, implementation or performance tests conducted. The January target is not guaranteed; prioritize end-to-end correctness over feature count.


## 20. Project progress and next phase

Phases 01–02 documented foundational knowledge; Phase 03 proposed methodology documented, detailed studies pending; Phase 04 proposed requirements baseline; Phase 05 functional design after alignment; Phases 06 architecture, 07 data/mock systems, 08 implementation/validation pending. Recommended direction: bounded configurable contractual assurance, combining AI semantic understanding, deterministic checks, grounded investigation, traceable findings, authorized resolution and monitoring.
