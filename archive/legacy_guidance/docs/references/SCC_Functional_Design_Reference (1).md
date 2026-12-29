# SCC — Functional Design Reference

Status: proposed v0.1, 14 December 2026. No approvals or implementation verification. SCC.md governs scope; Phase 01–04 references remain authoritative for their respective baselines. Target 18 January 2027 is not a feasibility guarantee.


## Functional design specification

Supplier Contract Control (SCC) • Version 0.1 • Proposed baseline. Consolidation of the 30-section Phase 05 discussion. All examples are synthetic and pre-tax; no live supplier actions or production write-back.

Purpose: translate Phase 04 requirements into product behaviour, user journeys, logical objects, interfaces and workflow states. This is not a technical architecture. Source basis: SCC.md, SCC_Domain_Reference.md, SCC_Systems_and_Workflows_Reference.md, SCC_Working_Methodology_Reference.md, SCC_Product_Requirements_Reference.md, and the Phase 05 conversation. Nine PRD decisions and twelve functional design decisions remain open.


```mermaid
flowchart TD

    a["ERP • CLM • QMS
EAM • Workforce • Documents"]

    b["Evidence management"]

    c["Contract intelligence"]

    d["Business context"]

    e["Compliance verification"]

    f["Bounded investigation"]

    g["Findings • Review • Resolution"]

    h["Goods"]

    i["Services"]

    j["Obligation & Recovery"]

    k["Workspaces • Dashboard • Alerts"]

    a --> b

    b --> c

    b --> d

    c --> e

    d --> e

    e --> f

    f --> g

    g --> h

    g --> i

    g --> j

    h --> k

    i --> k

    j --> k

```


Cross-cutting: continuous monitoring, access control, auditability and SLA/KPI management. Logical capabilities do not imply separate agents, services, servers or databases.


## 1–2 | Product structure and navigation

One application, three business modules, shared workspaces. Evidence-first, obligation-centric, continuous, explainable and bounded; recognize existing controls and require human accountability.

| Workspace | Purpose |

| --- | --- |

| Overview | Executive dashboard with drill-down |

| Suppliers | Consolidated supplier context |

| Contracts & Obligations | Document family, extraction, review and instances |

| Evidence | Records, documents, processing and source status |

| Goods Assurance | Pricing, quantities, acceptance, replacements, certificates |

| Services Assurance | Rates, hours, work, staffing, SLA |

| Obligation & Recovery | Rebate, warranty, credit and fulfillment |

| Findings & Actions | Single shared queue, detail, review and resolution |

| Monitoring & Alerts | Business changes, deadlines and processing activity |

| Administration | Sources, roles, policies and simulation |

Global filters: legal entity, plant, supplier, module, period, evaluation status and finding status. Show synthetic environment and freshness. A finding visible from multiple workspaces retains one identity and one economic impact. Do not build ten independent applications.


## 3 | Business objects and relationships

Conceptual objects, not physical database schema. Preserve stable identities, version history, many-to-many relationships and economic allocations.


```mermaid
flowchart TD

    s["Supplier"]

    c["Contract family"]

    d["Document versions"]

    o["Obligation definition"]

    i["Obligation instance"]

    e["Source evidence"]

    b["Connected context"]

    v["Verification definition"]

    x["Evaluation"]

    n["Investigation"]

    f["Finding"]

    a["Corrective action"]

    q["Claim"]

    u["Fulfillment evidence"]

    s --> c

    c --> d

    d --> o

    o --> i

    i --> b

    e --> b

    b --> x

    v --> x

    x --> n

    x --> f

    n --> f

    f --> a

    f --> q

    a --> u

    q --> u

    u -->|new evidence| e

```


Additional objects: evidence relationship (basis and validation), monitoring event (source or scheduled change), alert (notification), audit event (actor/action/time). Example identities SUP-001, CON-001-A02-V1, OBL-001, OBI-0045, EVAL-0102, INVEST-0032, FND-0042, ACT-0018, FUL-0012. Obligation ≠ finding ≠ claim.


## 4 | Roles and authorization

Personas are not necessarily distinct permission models. Enforce authorization at operation level, not merely by hiding interface controls.

| Role | Authority / responsibility |

| --- | --- |

| Executive viewer | Authorized aggregate metrics and outcomes |

| Procurement reviewer | Contract interpretation and commercial finding validation |

| Quality reviewer | Inspection, disposition and replacement evidence |

| Service reviewer | Work, staffing, hours and SLA evidence |

| Financial reviewer | Financial calculations, claims and settlement validation |

| Authorized approver | Action-specific delegated approval; separate individuals where required |

| Auditor | Authorized read-only evidence and decision history |

| Administrator | Sources, users and configuration; no automatic financial authority |


```mermaid
flowchart LR

    a["SCC detects
and investigates"]

    b["Procurement
validates terms"]

    c["Finance
validates amount"]

    d["Delegated approver
authorizes action"]

    e["Verify simulated
correction"]

    a --> b

    b --> c

    c --> d

    d --> e

```


Every role views only authorized contexts. Procurement/finance approve only with delegated authority; quality and service cannot approve financial corrections by default. Review reasons, actor, timestamp, evidence and original evaluation remain available.


## 5–6 | Dashboard and evidence workspace

The dashboard is an evidence-backed operational view, not an arbitrary AI supplier score. All shown figures are illustrative.

| Metric | All modules | Drill-down |

| --- | --- | --- |

| Coverage | 920/1,000 = 92% | Unique eligible contexts |

| Open findings | 27 (12 goods / 9 services / 6 recovery) | Filtered findings |

| Outstanding obligations | 18 | Unfulfilled instances |

| Potential exposure | INR 840,000 | Contributing calculations |

| Validated entitlement | INR 620,000 | Reviewed evidence |

| Simulated realized recovery | INR 210,000 | Verified settlement |


```mermaid
flowchart TD

    a["New record or document"]

    b["Register original
Check identity and duplicates"]

    c{"Readable and
supported?"}

    d["Extract, validate, normalize"]

    e{"Sufficient for
intended use?"}

    f["Available for evaluation"]

    g["Record processing limitation"]

    h["Flag evidence limitation"]

    i["Authorized review / retry"]

    a --> b

    b --> c

    c -->|Yes| d

    c -->|No| g

    d --> e

    e -->|Yes| f

    e -->|No| h

    g --> i

    h --> i

```


Evidence detail: original content, extracted fields, provenance (source ID/version/time), processing result and related objects. Separate processing, freshness, authority, accessibility and check-specific completeness. Example QI-001: 600 received, 580 accepted, 20 rejected, approved disposition v2, linked GR-001 and PO-4500123 line 10.


## 7 | Contract onboarding and obligation review

FR-CT: candidate extraction must not activate a consequential rule until authorized review. Preserve contract families, source clauses, versions, scope, hierarchy and approval status.


```mermaid
flowchart TD

    a["Select supplier / contract family"]

    b["Upload documents and versions"]

    c["Extract candidate obligations"]

    d["Map supported pattern"]

    e["Review source and parameters"]

    f{"Approved?"}

    g["Activate definition"]

    h["Revise interpretation"]

    i["Manual assessment"]

    j["Instantiate / monitor"]

    a --> b

    b --> c

    c --> d

    d --> e

    e --> f

    f -->|Yes| g

    f -->|Revise| h

    h --> e

    f -->|Unsupported| i

    g --> j

```


Contract detail: document versions, extracted obligations, applicable transactions, findings, decisions. Review original clause alongside candidate structured fields, source location and evidence requirements. Examples: replacement (valid notice, ten calendar days, no extra charge); price (INR 2,400, PO issue date and amendment effective date); annual retrospective rebate (2%, INR 20m threshold, exclusions from supporting schedule).


## 7–8 | Obligation states and supplier workspace

Definition approval, instance applicability, timing, fulfillment and compliance are independent dimensions.


```mermaid
flowchart TD

    a["Extracted"]

    b["Pending review"]

    c["Revision required"]

    d["Manual assessment"]

    e["Approved"]

    f["Active"]

    g["Suspended"]

    h["Superseded / retired"]

    a --> b

    b --> c

    c --> b

    b --> d

    b --> e

    e --> f

    f --> g

    g --> f

    f --> h

```


| Instance dimension | States |

| --- | --- |

| Applicability | Pending / applicable / not applicable |

| Timing | Not due / due / overdue / unknown deadline |

| Fulfillment | Open / partial / fulfilled |

| Evidence | Sufficient / insufficient / conflicting |

| Outcome | Compliant / potential discrepancy / substantiated deviation / exception |

Supplier profile: identity, legal entity/site, contracts, goods/services, obligations, findings, actions, recovery, source relationships and history. Example SUP-001 maps to ERP VENDOR-10001, CLM PARTY-019 and QMS ALPHA-COMP-09. Prefer trusted predefined mappings; selected semantic candidate links only. Common identity does not prove contract applicability.


## 9 | Business context and correlation

Assemble relevant evidence at the correct evaluation grain. Explicit links and approved mappings are preferred; ambiguous links must not establish consequential conclusions.


```mermaid
flowchart TD

    a["Required related record"]

    b{"Explicit reference?"}

    c{"Approved mapping?"}

    d["Validate record and scope"]

    e["Search candidate links"]

    f{"Adequately supported?"}

    g{"Reference valid?"}

    h["Supported relationship"]

    i["Unresolved / review"]

    a --> b

    b -->|Yes| d

    b -->|No| c

    c -->|Yes| d

    c -->|No| e

    e --> f

    f -->|Yes| h

    f -->|No| i

    d --> g

    g -->|Yes| h

    g -->|No| i

```


| Check | Context grain |

| --- | --- |

| Price | Contract version and invoice line |

| Accepted quantity | PO line, receipt, disposition, invoice allocations |

| Replacement | Rejection and obligation instance |

| Services | Contract, service period, qualifying work and billed lines |

| Availability | Covered asset/service and period |

| Rebate | Agreement, eligible spend population and period |

| Warranty | Asset, purchase, failure, coverage and exclusions |

Scope clarification remains open: minimum trusted assurance correlation and finding-specific comparison, not enterprise reconciliation or source correction.


## 10 | Verification execution

A reusable, versioned check receives approved contractual parameters. Retain each evaluation rather than overwriting prior results.


```mermaid
flowchart TD

    a["Obligation + check + context"]

    b{"Approved
interpretation?"}

    c{"Applicable?"}

    d{"Relevant / due?"}

    e{"Evidence sufficient?"}

    f["Execute deterministic check"]

    g{"Requirement met?"}

    h["Interpretation required"]

    i["Not applicable"]

    j["Not yet due"]

    k["Insufficient evidence"]

    l["Compliant"]

    m["Potential discrepancy
Investigate controls"]

    a --> b

    b -->|Yes| c

    b -->|No| h

    c -->|Yes| d

    c -->|No| i

    c -->|Uncertain| h

    d -->|Yes| e

    d -->|No| j

    e -->|Yes| f

    e -->|No| k

    f --> g

    g -->|Yes| l

    g -->|No| m

```


Check specification: ID, pattern, trigger, parameters, evidence, applicability, calculation, exceptions, outcome and traceability. CHK-01: compare applicable price to invoice rate × affected quantity, compatible currency/UOM; validate scope, pricing event and authorized adjustments. Exact rounding, allocations, dates and exceptions remain to be defined.


## 10 | Initial verification catalog

Fifteen P0 candidate checks remain provisional. Prioritize three vertical anchor workflows before expanding.

| Check | Rule / guard |

| --- | --- |

| CHK-01 Goods price | Applicable rate vs billed; valid amendment, currency/UOM |

| CHK-02 Accepted quantity | Eligible vs billed; allocations, returns, prior billing, replacements |

| CHK-03 Replacement quantity | Required vs accepted; link qualifying rejection |

| CHK-04 Replacement deadline | Fulfillment vs deadline; notice, calendar, extension |

| CHK-05 Replacement charge | Prohibited extra billing vs original settlement |

| CHK-06 Certificate | Required applicable document; distinguish unavailable access |

| CHK-07 Service rate | Agreed vs billed; role, category, effective date |

| CHK-08 Billable hours | Qualifying work vs billed; non-overlap, substitutes |

| CHK-09 Duplicate services | Same work billed again; verify allocations |

| CHK-10 Staffing | Qualifying coverage vs required; shift/absence rules |

| CHK-11 Availability | Contract formula; eligible period, exclusions, downtime attribution |

| CHK-12 Rebate entitlement | Retrospective eligible spend × rate after threshold |

| CHK-13 Rebate settlement | Entitlement vs verified settlement; due date, claim, dispute |

| CHK-14 Warranty | Asset, coverage start, cause, exclusions |

| CHK-15 Credit settlement | Verified fulfillment vs approved adjustment; posting ≠ settlement |

P1 candidates CHK-16 delivery deadline, CHK-17 delivery quantity, CHK-18 service credit, CHK-19 milestone payment, CHK-20 incremental rebate. No claim of arbitrary contract-to-rule generation.


## 11 | Intelligent investigation

Bounded AI selects relevant authorized evidence operations based on intermediate results. Exact calculations remain deterministic; humans authorize consequential decisions.


```mermaid
flowchart TD

    a["Discrepancy + objective
context and permissions"]

    b["Select evidence operation"]

    c["Retrieve contract / PO /
work / documents / controls"]

    d["Assess evidence and gaps"]

    e{"More evidence needed
and within limits?"}

    f["Request deterministic
recalculation"]

    g["Supported conclusion
or explicit escalation"]

    h["Access failure / budget /
material ambiguity"]

    a --> b

    b --> c

    c --> d

    d --> e

    e -->|Yes| b

    e -->|No| f

    c -->|Failure| h

    h --> g

    f --> g

```


| Service investigation step | Supported hours | Potential remainder |

| --- | --- | --- |

| Initial | 848 | INR 16,000 |

| 16 authorized substitute hours | 864 | INR 8,000 |

| 8 authorized offsite hours | 872 | INR 4,000 |

| Existing applied correction | 872 | INR 0 |

Invoice/SES 880 hours at INR 500. Stop on supported conclusion, missing access, material conflict, human interpretation or budget exhaustion. Record objective, operations, evidence and results; no source modifications, rule changes or approvals. No private model reasoning required.


## 12 | Findings and actions workspace

Single shared finding queue, filter/search by supplier, module, owner, priority, status and period. One record across all views.

| Finding / supplier | Context | Potential amount |

| --- | --- | --- |

| FND-0042 Alpha | Amendment price; PO match passed | INR 100,000 |

| FND-0043 Alpha | 30 replacements outstanding | Not assigned |

| FND-0044 Precision | Service investigation; SES approved | INR 4,000 |

| FND-0045 Alpha | Rebate; check existing claim | INR 200,000 |

| FND-0046 Beta | Existing ERP hold | INR 25,000 |

| FND-0047 Gamma | Certificate evidence unavailable | Not assigned |

Finding detail must answer what happened, expected contractual condition, evidence/calculations, impact, existing controls, uncertainty, next action and owner. FND-0042: contract INR 2,400, invoice/PO INR 2,500, quantity 1,000; INR 100,000 potential, zero verified recovery. Evidence CON-001-A02, PO-4500123, INV-7821, AP-VAL-001. Confirm applicability and adjustments.

Priority: transparent materiality, timing, contractual deadline, operational effect, existing control and evidence reliability; thresholds unapproved. Group overlapping economic effects with explicit context links; do not aggregate by supplier/PO alone. Preserve individual evaluation history.


## 13 | Workflow and state management

Independent dimensions: interpretation, applicability, fulfillment, evaluation, investigation, existing control, finding review, action execution and settlement. Do not overload one status.


```mermaid
flowchart TD

    a["Finding / assigned reviewer"]

    b["Review evidence"]

    c{"Review decision"}

    d["Investigate further"]

    e["Dismiss with reason"]

    f["Record authorized exception"]

    g["Validated finding"]

    h["Propose action"]

    i{"Authorized approval?"}

    j["Action in progress"]

    k{"Fulfillment verified?"}

    l["Closed"]

    a --> b

    b --> c

    c -->|More evidence| d

    d --> b

    c -->|Not substantiated| e

    c -->|Exception| f

    c -->|Validated| g

    g --> h

    h --> i

    i -->|Revise| h

    i -->|Approve| j

    j --> k

    k -->|Incomplete| j

    k -->|Yes| l

    l -->|New evidence| b

```


Transition guards: validation requires authorized evidence review; dismissal and overrides require rationale; exception requires approval evidence; approval requires delegated action-specific authority and prior reviews; completion requires verified evidence; closure requires all required outcomes or formal resolution; reversal can reopen. AI cannot approve.


## 14 | Goods assurance

FR-GD: pricing, acceptance, replacements, certificates, holds, returns and credits. Delivery/specification expansions remain candidates.


```mermaid
flowchart TD

    a["Executed agreement
and amendment"]

    b["Extract and validate
INR 2,400 rate"]

    c["ERP PO / invoice
INR 2,500 × 1,000"]

    d["Correlate and verify"]

    e["Potential INR 100,000"]

    f["Check applicability,
exceptions and controls"]

    g["Procurement + finance
review and approval"]

    h["Simulated correction
and verification"]

    a --> b

    b --> d

    c --> d

    d --> e

    e --> f

    f --> g

    g --> h

```


| Separate acceptance scenario | Eligible units | Potential difference |

| --- | --- | --- |

| 1,000 billed; 950 accepted | 950 | INR 125,000 |

| 20 accepted replacements | 970 | INR 75,000 |

| 50 accepted replacements | 1,000 | INR 0 |

Accepted-only contract, INR 2,500/unit. Original invoice eligibility may increase with accepted replacement; additional charge may be prohibited. Timeliness remains separate. Do not combine price and quantity examples without explicit allocation rules. Existing ERP hold is not newly prevented loss.


## 15 | Services assurance

FR-SV: time-based maintenance, qualifying hours, rates, staffing and one availability metric. Unsupported fixed-price/milestone models must not be evaluated with hourly rules.


```mermaid
flowchart TD

    a["Approved hourly terms"]

    b["PO / approved SES / invoice"]

    c["EAM work / reports / time"]

    d["Service-period context"]

    e["Verify hours and rate"]

    f{"Discrepancy?"}

    g["Compliant evaluation"]

    h["Investigate substitutes
and authorized work"]

    i["Recalculate and update finding"]

    j["Service owner + finance
review and simulated correction"]

    a --> d

    b --> d

    c --> d

    d --> e

    e --> f

    f -->|No| g

    f -->|Yes| h

    h --> i

    i --> j

```


Anchor: 880 hours × INR 500 = INR 440,000, initially 848 supported = INR 424,000; 24 authorized additional hours yield 872 supported and INR 4,000 potential difference. Existing applied correction may clear financial remainder while staffing/SLA remain separate. SES approval is evidence, not proof of all underlying work.

Availability example: 672 available / 700 eligible hours = 96% versus 98% target, shortfall two percentage points. Check chargeable downtime, exclusions and attribution. Invalid downtime greater than eligible hours must be rejected, not silently capped. Service credit requires separate contractual remedy.


## 16 | Supplier obligation and recovery

Entitlements can exist without invoice discrepancies. Shared replacement obligations must not be duplicated across modules.


```mermaid
flowchart TD

    a["Approved rebate terms"]

    b["Eligible purchasing spend"]

    c["Calculate entitlement"]

    d["Existing claims / settlements"]

    e["Outstanding position"]

    f{"Settlement due?"}

    g["Monitor deadline"]

    h{"Existing claim covers balance?"}

    i["Monitor existing claim"]

    j["Investigate and review"]

    k["Simulated claim / settlement
Verify fulfillment"]

    a --> c

    b --> c

    c --> e

    d --> e

    e --> f

    f -->|No| g

    f -->|Yes| h

    h -->|Yes| i

    h -->|No / uncertain| j

    j --> k

```


| State | Synthetic amount |

| --- | --- |

| Calculated entitlement: 2% × INR 25m | INR 500,000 |

| Previously settled | INR 300,000 |

| Potential outstanding | INR 200,000 |

| Validated and approved claim | INR 180,000 |

| Agreed settlement | INR 150,000 |

| Verified new settlement | INR 120,000 |

| Remaining agreed balance | INR 30,000 |

Document exclusions and negotiated reductions; never add stages or attribute prior settlement to SCC. Warranty: MOTOR-0045, 24 months from commissioning, failure after 18 months; verify cause, maintenance, notice, exclusions and existing remedy before candidate claim.


## 17–18 | Monitoring, alerts and metrics

Four modes: historical, event-triggered, scheduled, authorized on-demand. Re-evaluate affected contexts only; avoid repeated findings. Source failure is not supplier breach.


```mermaid
flowchart TD

    a["Evidence change"]

    b["Schedule / manual request"]

    c["Identify affected contexts
and applicable checks"]

    d["Evaluate and compare prior state"]

    e{"Outcome changed?"}

    f["Update monitoring history"]

    g["Update findings, obligations
and actions"]

    h["Alert and refresh dashboard"]

    a --> c

    b --> c

    c --> d

    d --> e

    e -->|No| f

    e -->|Yes| g

    g --> h

```


Alert recipients: procurement (commercial), quality (quality), service owner (work), approver (pending action), obligation owner (deadline), finance/procurement (settlement), administrator (source failures). Acknowledge alert without resolving issue. In-app notifications only.

| Metric family | Definition / treatment |

| --- | --- |

| Contractual SLA | Formula, period, source, exclusions, target and remedy |

| Internal SLA | Review, investigation, approval and action aging |

| Coverage | Unique completed applicable contexts / eligible population; incomplete handling open |

| Financial | Potential exposure, validated exposure/entitlement, approved claim, agreed settlement, posted adjustment, realized recovery, avoidance, existing protection: separate, non-additive |


## 19–20 | Administration and simulation

Configure sources, roles, trusted mappings, supported check enablement, monitoring schedules, in-app alerts, processing history and audit. Do not build generic workflow builder or arbitrary executable formula generation.


```mermaid
flowchart LR

    a["Scenario runner
advance time / reset"]

    b["Mock ERP / QMS / EAM
source events"]

    c["Normal evidence ingestion"]

    d["Normal monitoring and checks"]

    e["Observed findings / updates
verified outcomes"]

    a --> b

    b --> c

    c --> d

    d --> e

```


| Scenario date | Source event | Expected SCC behaviour |

| --- | --- | --- |

| 15 Dec | 1,000 received | Acceptance pending; no conclusion |

| 16 Dec | 950 accepted, 50 rejected; notice | Replacement active, not overdue |

| 18 Dec | 1,000 invoiced | INR 125,000 potential |

| 20 Dec | 20 replacements accepted | INR 75,000; 30 outstanding |

| 27 Dec | Scheduled check after 26 Dec deadline | Potential overdue, check extensions/freshness |

| 29 Dec | 30 remaining accepted | Quantity difference clears; historical late fulfillment remains |

Reset restores reproducible source state. Simulation is separate from customer functionality. All dates are synthetic; future events are scenario events, not real occurrences.


## 21–23 | Reliability, audit and AI boundaries

Fail safely: unresolved outcomes are preferable to unsupported compliance or breach assertions.

| Exception | Expected response |

| --- | --- |

| Extraction failure or ambiguous contract | Preserve source; prevent activation; review |

| Missing/stale evidence or source outage | Disclose limitation; insufficient evidence |

| Uncertain mapping | No unsupported link |

| Invalid quantity/financial input | Reject or isolate |

| Duplicate event | No duplicate economic result |

| Amendment / changed quality decision | Re-evaluate, retain history |

| Existing hold/claim/credit | Recognize; avoid duplicate attribution |

| AI cannot conclude / tool failure | Record failure, escalate; do not invent evidence |

| Unauthorized action | Reject operation |

| Reversal / failed replacement | Reassess and reopen as appropriate |

| Malicious document instruction | Treat as untrusted evidence |

Audit: retain source/version/time, clause and corrected extraction, approved parameters, relationship basis, check version/inputs/results, AI objective and tool outcomes, finding changes, actor/role/reason/timestamp for approval, fulfillment evidence and reopening rationale. Application-level history only; production tamper-evident retention deferred.

AI: semantic extraction, selected candidate links, bounded evidence discovery, grounded explanation. Conventional software: normalization, identity, exact calculations, state and monitoring. Humans: interpretation, evidence validation and authorization. No multi-agent architecture implied. Service investigation sequence: retrieve terms → substitute approval → offsite work → calculate INR 4,000 → retrieve applied correction → calculate zero → report residual nonfinancial issues.


## 24–25 | Traceability and acceptance

Family-level mapping from working methodology to user-facing function and PRD acceptance tests; individual coverage remains to be refined.

| Design area | Requirement family / tests |

| --- | --- |

| Evidence | FR-EV; AT-17,18 |

| Contract/obligation | FR-CT, FR-AI; AT-01,19 |

| Context | FR-CR; AT-01,02,07,14 |

| Verification | FR-CV; AT-01–14,22 |

| Investigation | FR-IV, FR-AI; AT-05,07–09,13 |

| Goods | FR-GD; AT-01–06 |

| Services | FR-SV; AT-07–09 |

| Recovery | FR-OR, FR-RC; AT-10–16 |

| Finding/review | FR-FD, FR-RV; AT-19,20 |

| Monitoring | FR-MN; AT-03,04,06,16,17 |

| Dashboard / metrics | FR-DB, FR-KP; derived case metrics |

| Simulation / security | DR-01–10, NFR-SC, NFR-AU; AT-20,21 |

Functional component mapping: evidence workspace → acquisition; contracts → understanding; supplier/finding detail → correlation; module views → verification; finding detail → investigation; findings/actions → review and closure; monitoring → events; overview → metrics.


## 25 | Additional functional acceptance tests

Proposed, not executed. These augment the 22 PRD tests.

| ID | Scenario → expected behaviour |

| --- | --- |

| FD-AT-01 | Unapproved obligation → no consequential rule activation |

| FD-AT-02 | Superseded obligation → applicable new version, historical results preserved |

| FD-AT-03 | Ambiguous supplier link → no unsupported correlation |

| FD-AT-04 | Finding in two views → one underlying record and impact |

| FD-AT-05 | Alert acknowledged → obligation remains open |

| FD-AT-06 | Ingestion failure → freshness warning, not breach |

| FD-AT-07 | Auditor → authorized read-only; modification rejected |

| FD-AT-08 | Premature financial approval → reject |

| FD-AT-09 | Late replacement → fulfilled plus historical lateness |

| FD-AT-10 | Settlement reversal → reassess and reopen |

| FD-AT-11 | Fixed-price service → no hourly check |

| FD-AT-12 | Scenario reset → reproducible source state |

Tests must establish observed behaviour, not merely generated code or dashboard appearance. Include compliant, incomplete, ambiguous, legitimate exception and already-controlled cases.


## 26–30 | Delivery, decisions and next phase

Three vertical workflows first: goods amendment, hourly service investigation, retrospective rebate and simulated settlement. Then prioritize quality/replacement lifecycle. Reuse workspaces and shared list/detail patterns; defer generic chatbot, arbitrary rules, separate agents, full ERP simulation, advanced analytics and production execution.

| Decision (all open) | Recommendation |

| --- | --- |

| FD-D01 | One application, three modules, shared workspaces |

| FD-D02 | Separate obligation, evaluation, investigation, finding, action, fulfillment |

| FD-D03 | Trusted predefined supplier mappings |

| FD-D04 | Authorized contractual validation before activation |

| FD-D05 | Reusable parameterized supported checks |

| FD-D06 | Bounded evidence investigation and deterministic calculation |

| FD-D07 | One shared finding across views |

| FD-D08 | Independent state dimensions |

| FD-D09 | Operation-level delegated authorization |

| FD-D10 | Affected-context re-evaluation |

| FD-D11 | Simulation modifies source evidence |

| FD-D12 | Three anchor workflows before catalog expansion |

Phase 04 D-01–D-09 remain open; correlation boundary especially important. Phase 06 must derive architecture from responsibilities: document/structured storage, AI evidence access, events/scheduling, permissions, simulation, coding agents, deployment and validation. No graph database, streaming system or multi-agent framework implied.

Reliability: coherent proposed baseline, not approved. Exact check rules (allocation, rounding, time, exceptions), metric denominators and approval authority require alignment. Customer workflows, usability, differentiation, effort, capacity, performance and January feasibility are unvalidated. No implementation, new practitioner research or tests performed. Phases 01–02 foundational; 03 methodology proposed; 04 PRD proposed; 05 functional design proposed; 06 architecture next; 07 data/mock; 08 build/validate.