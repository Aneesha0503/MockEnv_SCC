## 1. Role and project objective

Act as a senior enterprise software architect, manufacturing domain expert, data engineer, backend engineer and QA engineer.

Design, implement and validate a standalone **Mock Manufacturing Enterprise Environment** for the Supplier Contract Control (SCC) platform.

SCC is an AI-enabled supplier contract compliance and assurance platform that consumes enterprise information to verify whether suppliers have fulfilled their contractual obligations.

The objective of this project is to simulate a realistic manufacturing enterprise ecosystem that produces and exposes the contractual, operational and financial evidence required by SCC.

### Important architectural boundary

This project is **NOT the SCC application itself**.

The mock environment must:

- Simulate enterprise business processes.
- Generate realistic synthetic data.
- Maintain interconnected enterprise records.
- Generate enterprise documents.
- Expose source-system APIs.
- Simulate ongoing business events.
- Support repeatable demonstrations and testing.

The mock environment must not:

- Perform SCC contractual compliance verification.
- Extract contractual obligations using AI.
- Generate SCC compliance findings.
- Calculate SCC financial exposure.
- Implement the SCC knowledge model.
- Interpret supplier liability.
- Implement the SCC dashboard.
- Depend on an LLM or external AI service.

SCC will be developed separately and consume information exposed by this environment.

---

## 2. Architecture

Implement a modular mock enterprise application with the following logical architecture:

```mermaid
flowchart TD
    G["Synthetic Data Generator"]
    D["Document Generator"]
    R["Scenario Runner"]
    C["Synthetic Clock"]

    subgraph ENV["Mock Manufacturing Enterprise"]
        DB[("PostgreSQL")]
        ERP["ERP Module"]
        CLM["CLM Module"]
        QMS["QMS Module"]
        EAM["EAM / CMMS Module"]
        WFM["Workforce Module"]
        DOC["Document Repository"]

        ERP --> DB
        CLM --> DB
        QMS --> DB
        EAM --> DB
        WFM --> DB
        DOC --> DB
    end

    G --> ERP
    G --> CLM
    G --> QMS
    G --> EAM
    G --> WFM
    D --> DOC
    C --> R
    R --> ENV

    ENV --> API["Mock Enterprise REST APIs"]
    API --> SCC["External SCC Application"]
```

### Architectural requirements

1. Use a modular monolith instead of unnecessary microservices.
2. Maintain logical boundaries between simulated enterprise systems.
3. Use separate PostgreSQL schemas for each logical system.
4. Provide logically separated API namespaces.
5. Maintain consistent business relationships across systems.
6. Preserve source-specific identifiers and provenance.
7. Provide repeatable data generation and simulation.
8. Ensure that the mock environment can operate without SCC.
9. Allow additional enterprise sources to be introduced later.
10. Keep infrastructure and operating costs minimal.

---

## 3. Technology stack

Use the following proposed technology stack unless a material compatibility issue requires a justified alternative.

| Layer                 | Technology                                     |
| --------------------- | ---------------------------------------------- |
| Backend               | Python                                         |
| REST APIs             | FastAPI                                        |
| Data validation       | Pydantic                                       |
| Database              | PostgreSQL                                     |
| ORM                   | SQLAlchemy                                     |
| Database migrations   | Alembic                                        |
| Synthetic data        | Python, Faker where appropriate                |
| Monetary calculations | Python Decimal and PostgreSQL NUMERIC          |
| Document generation   | python-docx, ReportLab or suitable equivalents |
| Email generation      | Python standard email library                  |
| Configuration         | YAML and environment variables                 |
| API documentation     | OpenAPI / Swagger UI                           |
| Testing               | pytest                                         |
| Containerization      | Docker Compose                                 |
| File storage          | Persistent local filesystem                    |
| Logging               | Structured Python logging                      |

The project should run locally on Windows with Docker Desktop or WSL-compatible tooling.

Avoid paid services, external API subscriptions, Kubernetes, message brokers, vector databases and AI model dependencies.

Select compatible dependency versions and provide a reproducible dependency configuration.

---

# 4. Mock enterprise systems

Implement the following six enterprise information domains.

| System                        | PostgreSQL schema | Responsibility                                        |
| ----------------------------- | ----------------- | ----------------------------------------------------- |
| ERP                           | `erp`             | Procurement, inventory, AP, payments and settlements  |
| Contract Lifecycle Management | `clm`             | Contracts, amendments and commercial terms            |
| Quality Management System     | `qms`             | Inspection, quality acceptance and corrective actions |
| Enterprise Asset Management   | `eam`             | Assets, maintenance and service execution             |
| Workforce Management          | `wfm`             | Contractor staffing, attendance and time records      |
| Document Management           | `dms`             | Documents, emails, attachments and business evidence  |

Additional supporting schemas:

| Schema       | Responsibility                                        |
| ------------ | ----------------------------------------------------- |
| `reference`  | Shared synthetic organizational and reference data    |
| `simulation` | Scenario execution, simulated clock and event history |

A future `external_data` schema may be introduced for UC4. Do not make it a prerequisite for the first working version.

---

# 5. Database design requirements

The following represents the minimum logical entity catalog.

Before implementation, create a detailed database dictionary containing:

- Table name.
- Business purpose.
- Row-level grain.
- Columns and data types.
- Primary keys.
- Foreign keys or explicit source reference relationships.
- Nullability.
- Allowed values.
- Business constraints.
- Synthetic data generation logic.
- Source system ownership.

The following table names are proposed. Adjustments are permitted if documented and justified.

## 5.1 Shared reference data

| Table                                  | Purpose                                                      |
| -------------------------------------- | ------------------------------------------------------------ |
| `reference.legal_entities`             | Manufacturing enterprise legal entities                      |
| `reference.plants`                     | Manufacturing facilities                                     |
| `reference.departments`                | Procurement, quality, finance, maintenance, etc.             |
| `reference.cost_centers`               | Organizational cost allocation                               |
| `reference.currencies`                 | Transaction currencies                                       |
| `reference.units_of_measure`           | Units, kilograms, hours, litres, etc.                        |
| `reference.supplier_categories`        | Goods and services categories                                |
| `reference.supplier_identity_mappings` | Trusted supplier identity mappings between simulated systems |

Shared reference records are synthetic fixtures. Do not turn this schema into an SCC knowledge model.

---

## 5.2 ERP module

The ERP module represents procurement, inventory, accounts payable and financial settlement.

| Table                          | Grain / responsibility                          |
| ------------------------------ | ----------------------------------------------- |
| `erp.suppliers`                | One supplier                                    |
| `erp.supplier_contacts`        | One supplier contact                            |
| `erp.materials`                | One material or component                       |
| `erp.services`                 | One service catalog item                        |
| `erp.purchase_orders`          | One purchase order                              |
| `erp.purchase_order_lines`     | One PO line                                     |
| `erp.purchase_order_schedules` | One scheduled delivery for a PO line            |
| `erp.goods_receipts`           | One receipt transaction                         |
| `erp.goods_receipt_lines`      | One material receipt line                       |
| `erp.goods_returns`            | One returned quantity transaction               |
| `erp.service_entry_sheets`     | One service acceptance record                   |
| `erp.service_entry_lines`      | One accepted service line                       |
| `erp.invoices`                 | One supplier invoice                            |
| `erp.invoice_lines`            | One invoiced goods or service line              |
| `erp.invoice_allocations`      | One allocation to a PO, receipt or service line |
| `erp.invoice_controls`         | One existing invoice validation or hold         |
| `erp.payments`                 | One payment transaction                         |
| `erp.payment_allocations`      | One payment allocation against an invoice       |
| `erp.credit_notes`             | One supplier credit note                        |
| `erp.credit_note_lines`        | One credit allocation                           |
| `erp.rebate_programs`          | One commercial rebate program                   |
| `erp.rebate_claims`            | One rebate claim                                |
| `erp.settlements`              | One financial settlement                        |

### Required business relationships

```text
Supplier
  └── Purchase Order
       └── Purchase Order Line
            ├── Delivery Schedule
            ├── Goods Receipt Line
            ├── Service Entry Line
            └── Invoice Allocation
                  └── Invoice Line
                       ├── Payment Allocation
                       └── Credit / Adjustment
```

### Required ERP behaviours

- One PO can have multiple line items.
- One PO line can have multiple deliveries.
- One PO line can have multiple invoices.
- An invoice may reference multiple applicable transactions.
- Goods can be received before or after invoice arrival.
- Invoice holds, approvals, payment and settlement are separate states.
- Partial payments and partial credits are supported.
- Replacement goods reference the original rejected or returned goods.
- All transaction dates and amounts must be logically consistent.
- Existing ERP controls should be represented, including scenarios where an existing hold already protects the enterprise from an unsupported payment.

---

## 5.3 CLM module

The CLM module simulates an enterprise Contract Lifecycle Management system.

| Table                          | Grain / responsibility                  |
| ------------------------------ | --------------------------------------- |
| `clm.supplier_records`         | Supplier identity within CLM            |
| `clm.contracts`                | One contractual relationship            |
| `clm.contract_versions`        | One version of a contract               |
| `clm.contract_amendments`      | One contractual amendment               |
| `clm.contract_documents`       | One document associated with a contract |
| `clm.pricing_schedules`        | One contractual pricing condition       |
| `clm.statements_of_work`       | One SOW                                 |
| `clm.service_level_agreements` | One SLA agreement                       |
| `clm.service_rate_cards`       | One contracted service rate             |
| `clm.quality_requirements`     | One configured quality condition        |
| `clm.rebate_terms`             | One rebate condition                    |
| `clm.warranty_terms`           | One warranty condition                  |
| `clm.authorized_exceptions`    | One documented contractual exception    |

### Contract types

Generate synthetic contracts representing:

- Raw material supply.
- Automotive component supply.
- Electronic component supply.
- Equipment supply.
- Preventive maintenance.
- Corrective maintenance.
- Facility management.
- Time-based contractor services.
- Commercial rebate agreements.
- Warranty agreements.

### Important distinction

Structured contractual conditions may exist where the simulated enterprise would realistically maintain them.

However:

- Some terms should exist only in executed contract documents.
- Some agreements should contain amendments and conflicting historical terms.
- Do not generate an AI-extracted obligation registry.
- Do not generate SCC executable rules.
- Do not expose the complete generation templates as business evidence.

The mock environment must allow SCC to demonstrate genuine document understanding rather than receive precomputed SCC answers.

---

## 5.4 Quality Management System

| Table                             | Grain / responsibility                          |
| --------------------------------- | ----------------------------------------------- |
| `qms.supplier_records`            | Supplier identity within QMS                    |
| `qms.inspection_lots`             | One inspection lot                              |
| `qms.inspection_results`          | One inspection characteristic result            |
| `qms.quality_dispositions`        | One authorized acceptance or rejection decision |
| `qms.non_conformances`            | One quality issue                               |
| `qms.defect_records`              | One recorded defect                             |
| `qms.supplier_corrective_actions` | One corrective action request                   |
| `qms.replacement_requests`        | One replacement obligation request              |
| `qms.replacement_receipts`        | One replacement delivery                        |
| `qms.certificates`                | One quality certificate record                  |

### Quality workflow

```text
Goods received
      ↓
Inspection lot created
      ↓
Inspection performed
      ↓
Quality disposition
      ├── Accepted
      ├── Rejected
      ├── Conditionally accepted
      └── Rework required
              ↓
     Corrective action / Replacement
              ↓
     Replacement inspection and acceptance
```

Quality records must reference the actual ERP material, receipt line and supplier context.

Inspection sample quantities must not be incorrectly treated as the total accepted quantities.

---

## 5.5 EAM / CMMS module

| Table                            | Grain / responsibility            |
| -------------------------------- | --------------------------------- |
| `eam.assets`                     | One physical asset                |
| `eam.asset_components`           | One component of an asset         |
| `eam.asset_failure_events`       | One asset failure                 |
| `eam.maintenance_requests`       | One maintenance request           |
| `eam.work_orders`                | One work order                    |
| `eam.work_order_tasks`           | One maintenance task              |
| `eam.work_assignments`           | One assigned resource             |
| `eam.labor_actuals`              | One recorded labor activity       |
| `eam.material_actuals`           | One material consumption activity |
| `eam.service_completion_records` | One documented service completion |
| `eam.downtime_events`            | One downtime period               |
| `eam.warranty_claims`            | One warranty claim                |

### Maintenance workflow

```text
Asset failure / Maintenance schedule
                ↓
        Maintenance request
                ↓
           Work order
                ↓
         Supplier assignment
                ↓
      Work and resource records
                ↓
          Service completion
                ↓
         ERP service acceptance
                ↓
                Invoice
```

Support both time-based and milestone/service-completion-based billing scenarios.

---

## 5.6 Workforce Management module

| Table                        | Grain / responsibility               |
| ---------------------------- | ------------------------------------ |
| `wfm.contractor_resources`   | One contractor resource              |
| `wfm.resource_roles`         | One role definition                  |
| `wfm.resource_assignments`   | One assignment to site or work order |
| `wfm.shift_schedules`        | One scheduled shift                  |
| `wfm.attendance_records`     | One attendance event or daily record |
| `wfm.timesheets`             | One timesheet                        |
| `wfm.timesheet_entries`      | One recorded time entry              |
| `wfm.timesheet_approvals`    | One approval decision                |
| `wfm.substitution_approvals` | One authorized resource substitution |
| `wfm.work_exceptions`        | One authorized work exception        |

Generate realistic distinctions between:

- Scheduled hours.
- Attendance hours.
- Recorded working hours.
- Approved billable hours.
- Invoiced hours.

Do not assume that attendance conclusively proves service performance or billing eligibility.

---

## 5.7 Document Management module

| Table                   | Grain / responsibility                        |
| ----------------------- | --------------------------------------------- |
| `dms.documents`         | One business document                         |
| `dms.document_versions` | One document version                          |
| `dms.document_links`    | One association with a source business entity |
| `dms.emails`            | One email                                     |
| `dms.email_attachments` | One email attachment                          |
| `dms.document_metadata` | Additional document attributes                |

### Required synthetic document types

| Document type                 | Format     |
| ----------------------------- | ---------- |
| Master Supplier Agreement     | PDF / DOCX |
| Contract amendment            | PDF        |
| Statement of Work             | PDF        |
| Service Level Agreement       | PDF        |
| Pricing schedule              | PDF / CSV  |
| Supplier invoice              | PDF        |
| Quality inspection report     | PDF        |
| Supplier quality certificate  | PDF        |
| Maintenance completion report | PDF        |
| Warranty certificate          | PDF        |
| Supplier correspondence       | EML        |
| Approval email                | EML        |
| Credit note                   | PDF        |

Documents must contain meaningful business content, not placeholder text.

Every generated document must be consistent with its corresponding structured records, except where an intentional evidence conflict is part of a test scenario.

Preserve document identifiers, version, source system, business context, issue date and file checksum.

---

# 6. Cross-system relationship requirements

The data must represent one connected enterprise ecosystem.

Do not generate each database table independently with random values.

The following relationships must be supported:

| Source                   | Relationship       | Destination                                |
| ------------------------ | ------------------ | ------------------------------------------ |
| ERP supplier             | Has agreement with | CLM contract                               |
| CLM contract             | Governs            | ERP purchase order                         |
| ERP PO line              | Fulfilled through  | ERP goods receipt line                     |
| Goods receipt line       | Inspected through  | QMS inspection lot                         |
| Quality disposition      | May trigger        | Replacement request                        |
| CLM service agreement    | Governs            | EAM work order                             |
| EAM work order           | Supported by       | WFM assignments and timesheets             |
| EAM work completion      | Supports           | ERP service entry                          |
| ERP invoice              | Billed against     | PO, receipt or service acceptance          |
| ERP payment              | Settles            | Invoice                                    |
| ERP credit or settlement | Resolves           | Referenced transaction or claim            |
| Business document        | Supports           | Contract, transaction or operational event |

Use consistent identifiers and preserve one-to-many and many-to-many relationships.

Where different source systems use different supplier IDs, provide trusted mapping fixtures. Do not require enterprise-wide entity resolution for the MVP.

---

# 7. Synthetic enterprise configuration

Create a configurable fictional manufacturing company.

A suitable initial configuration is:

| Dimension                 |        Proposed dataset size |
| ------------------------- | ---------------------------: |
| Manufacturing enterprise  |                            1 |
| Manufacturing plants      |                            2 |
| Suppliers                 |                           20 |
| Goods suppliers           |                           12 |
| Services suppliers        |                            8 |
| Contracts                 |                           30 |
| Materials/components      |                           80 |
| Services                  |                           20 |
| Purchase orders           |                      150–200 |
| PO lines                  |                      300–600 |
| Goods receipts            |                      200–400 |
| Quality inspections       |                      150–300 |
| Assets                    |                           50 |
| Maintenance work orders   |                      100–200 |
| Contractor resources      |                        40–60 |
| Timesheet entries         |                    500–1,500 |
| Supplier invoices         |                      150–300 |
| Business documents        | Based on linked transactions |
| Controlled test scenarios |              Initially 10–15 |

These are configurable starting targets, not hardcoded requirements.

### Synthetic data requirements

- Generate realistic manufacturing-related supplier categories.
- Generate historical activity covering at least 12 months.
- Include sufficient historical eligible spend for annual rebate calculations.
- Use a fixed configurable random seed.
- Generate consistent commercial values.
- Represent realistic transaction sequences.
- Support configurable supplier and transaction volumes.
- Distinguish business dates from record creation and update timestamps.
- Use appropriate currencies and units of measure.
- Ensure random background data cannot accidentally invalidate controlled test scenarios.

Generate a balanced dataset containing:

1. Fully compliant transactions.
2. Genuine contractual discrepancies.
3. Legitimate contractual exceptions.
4. Missing supporting evidence.
5. Conflicting evidence.
6. Existing ERP controls.
7. Partial fulfillment.
8. Pending transactions.
9. Completed corrective actions.
10. Reversals and historical changes.

---

# 8. Mandatory controlled test scenarios

Controlled scenarios must be explicitly constructed with known expected outputs rather than relying on randomly generated discrepancies.

## UC1 — Goods Supplier Compliance

### Scenario G01: Contract amendment price discrepancy

| Parameter                              |    Value |
| -------------------------------------- | -------: |
| Original contract price                |   ₹2,500 |
| Applicable amended price               |   ₹2,400 |
| PO unit price                          |   ₹2,500 |
| Invoice unit price                     |   ₹2,500 |
| Quantity                               |    1,000 |
| Expected initial potential discrepancy | ₹100,000 |

The mock ERP's standard PO-to-invoice price match may pass because both contain ₹2,500.

The executed contract amendment should establish ₹2,400 as the applicable price.

### Scenario G02: Invoicing rejected goods

| Parameter                              |    Value |
| -------------------------------------- | -------: |
| Received quantity                      |    1,000 |
| Accepted quantity                      |      950 |
| Rejected quantity                      |       50 |
| Invoiced quantity                      |    1,000 |
| Unit price                             |   ₹2,500 |
| Expected initial potential discrepancy | ₹125,000 |

Contract terms should specify payment eligibility based on accepted quantities.

### Scenario G03: Replacement lifecycle

Continue G02 through simulated events.

| Event                              | Accepted total | Potential unsupported amount |
| ---------------------------------- | -------------: | ---------------------------: |
| Initial quality acceptance         |            950 |                     ₹125,000 |
| 20 replacements accepted           |            970 |                      ₹75,000 |
| Remaining 30 replacements accepted |          1,000 |                           ₹0 |

The replacement records must reference the original rejection.

Also support a replacement deadline breach, independently of eventual fulfillment.

### Scenario G04: Existing ERP payment hold

Generate a similar quality discrepancy where the ERP has already blocked the unsupported amount.

The mock environment exposes the hold and its reason. SCC must determine whether additional value is available rather than claim the existing protection as a new benefit.

### Scenario G05: Compliant goods purchase

Create a completely valid purchase order, receipt, quality acceptance, invoice and payment lifecycle.

---

## UC2 — Services Supplier Compliance

### Scenario S01: Unsupported service hours

| Parameter                              |     Value |
| -------------------------------------- | --------: |
| Contractual rate                       | ₹500/hour |
| Service entry hours                    |       880 |
| Invoiced hours                         |       880 |
| Initially supported hours              |       848 |
| Expected initial potential discrepancy |   ₹16,000 |

Generate approved service entry records alongside underlying operational evidence that initially supports only 848 hours.

### Scenario S02: Authorized service exceptions

Extend S01 with additional evidence:

- 16 approved substitute hours.
- 8 authorized offsite work hours.

| Parameter                     |  Value |
| ----------------------------- | -----: |
| Initially supported hours     |    848 |
| Additional supported hours    |     24 |
| Revised supported hours       |    872 |
| Remaining unsupported hours   |      8 |
| Revised potential discrepancy | ₹4,000 |

This scenario should demonstrate why additional evidence may change the original finding.

### Scenario S03: Service-level performance breach

| Parameter                  | Value |
| -------------------------- | ----: |
| Contractual availability   |   98% |
| Applicable operating hours |   700 |
| Available hours            |   672 |
| Actual availability        |   96% |

Generate the SLA document and associated asset downtime records.

A financial service credit should only be expected when an applicable contractual remedy is explicitly provided.

### Scenario S04: Compliant service invoice

All contracted rates, approved service hours, work-order evidence and invoice records agree.

---

## UC3 — Supplier Obligation & Recovery

### Scenario R01: Outstanding contractual rebate

| Parameter                             |       Value |
| ------------------------------------- | ----------: |
| Eligible historical spend             | ₹25,000,000 |
| Contractual retrospective rebate rate |          2% |
| Calculated entitlement                |    ₹500,000 |
| Verified settled rebate amount        |    ₹300,000 |
| Potential outstanding entitlement     |    ₹200,000 |

Include settlement dates, eligible transaction definitions, exclusions and existing claims.

### Scenario R02: Warranty entitlement

- Equipment carries a 24-month warranty.
- Equipment fails after 18 months.
- Maintenance team raises a work order.
- A replacement component is purchased.
- Warranty applicability and existing warranty actions are available as evidence.

Do not assume the full purchase amount is recoverable without contractual eligibility.

### Scenario R03: Partial settlement

Simulate the following progression through enterprise financial records:

| Stage                                 |   Amount |
| ------------------------------------- | -------: |
| Initially identified potential amount | ₹200,000 |
| Approved claim                        | ₹180,000 |
| Agreed settlement                     | ₹150,000 |
| Realized settlement                   | ₹120,000 |
| Outstanding agreed settlement         |  ₹30,000 |

Preserve the differences between claim, credit and actual settlement.

### Test ground truth

Maintain a separate test fixture manifest containing known expected scenario results.

Do not expose expected SCC findings or classifications through normal enterprise APIs. Ground truth is for development and acceptance testing only.

---

# 9. Mock REST API requirements

Expose each logical source through clearly separated API namespaces.

| Source    | Base API path |
| --------- | ------------- |
| ERP       | `/api/v1/erp` |
| CLM       | `/api/v1/clm` |
| QMS       | `/api/v1/qms` |
| EAM       | `/api/v1/eam` |
| Workforce | `/api/v1/wfm` |
| Documents | `/api/v1/dms` |

### Example endpoints

```http
GET /api/v1/erp/suppliers
GET /api/v1/erp/purchase-orders
GET /api/v1/erp/purchase-orders/{id}
GET /api/v1/erp/goods-receipts
GET /api/v1/erp/service-entries
GET /api/v1/erp/invoices
GET /api/v1/erp/payments
GET /api/v1/erp/credit-notes

GET /api/v1/clm/contracts
GET /api/v1/clm/contracts/{id}
GET /api/v1/clm/contracts/{id}/amendments

GET /api/v1/qms/inspection-lots
GET /api/v1/qms/quality-dispositions
GET /api/v1/qms/non-conformances
GET /api/v1/qms/replacement-requests

GET /api/v1/eam/assets
GET /api/v1/eam/work-orders
GET /api/v1/eam/downtime-events

GET /api/v1/wfm/timesheets
GET /api/v1/wfm/attendance-records

GET /api/v1/dms/documents
GET /api/v1/dms/documents/{id}/download
GET /api/v1/dms/emails
```

### API capabilities

- Pagination.
- Filtering by supplier, plant, status and date.
- Filtering by `updated_since` for incremental ingestion.
- Retrieval by source record identifier.
- Consistent response structures.
- Stable record identifiers.
- Business timestamps and record update timestamps.
- Document content download.
- Appropriate HTTP status codes.
- OpenAPI documentation.
- Basic local access authentication.

Example response:

```json
{
  "source_system": "ERP",
  "data": [],
  "pagination": {
    "limit": 100,
    "offset": 0,
    "total": 250
  }
}
```

The APIs consumed by SCC should be read-only.

Simulation and administrative write operations must use separate, protected endpoints.

Do not claim that these APIs are actual SAP, Oracle, Icertis or Maximo APIs. They are representative synthetic interfaces.

---

# 10. Scenario Runner and Synthetic Clock

Build a simulation mechanism to demonstrate continuous monitoring.

The scenario runner must modify mock enterprise records, not directly create SCC outcomes.

```mermaid
flowchart LR
    A["Advance Synthetic Clock"] --> B["Execute Due Scenario Event"]
    B --> C["Update Mock Enterprise Records"]
    C --> D["Expose Updated Source Data"]
    D --> E["SCC Ingestion"]
    E --> F["SCC Verification"]
```

### Supported capabilities

- Initialize a scenario.
- Reset the environment.
- Advance simulated time.
- Execute the next scheduled business event.
- Simulate creation of new transactions.
- Simulate updates to existing transactions.
- Simulate contract amendments.
- Simulate supplier response documents.
- Simulate replacements and credits.
- Simulate payment and settlement.
- Replay an entire controlled scenario.

### Administration endpoints

```http
GET  /api/v1/simulation/scenarios
GET  /api/v1/simulation/status
POST /api/v1/simulation/reset
POST /api/v1/simulation/scenarios/{id}/initialize
POST /api/v1/simulation/clock/advance
POST /api/v1/simulation/events/next
```

These endpoints must be protected and separate from the normal read-only source interface.

### Reliability requirements

- Repeated event execution must not duplicate records.
- Database updates should use transactions.
- Event history must be retained.
- Reset must restore a reproducible initial state.
- The synthetic clock must not be confused with the host system clock.
- Incremental source APIs should expose changes correctly.

---

# 11. Future UC4 — External Data

Do not implement comprehensive external risk monitoring during the initial build.

The environment should allow a future logical schema:

```text
external_data
├── fx_rates
├── tariff_rates
├── price_indices
└── external_events
```

For a future demonstration, synthetic FX rates or tariff changes should be sufficient.

Ensure that the existing architecture supports:

- Currency codes.
- Contract effective dates.
- Transaction dates.
- Additional source adapters.
- Configurable event types.

Do not introduce real external API subscriptions or dependencies unless separately approved.

---

# 12. Suggested project structure

```text
scc-mock-environment/
│
├── README.md
├── docker-compose.yml
├── Dockerfile
├── .env.example
├── pyproject.toml
├── alembic.ini
│
├── app/
│   ├── main.py
│   │
│   ├── core/
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── security.py
│   │   └── logging.py
│   │
│   ├── modules/
│   │   ├── reference/
│   │   ├── erp/
│   │   ├── clm/
│   │   ├── qms/
│   │   ├── eam/
│   │   ├── wfm/
│   │   └── dms/
│   │
│   ├── generation/
│   │   ├── master_data.py
│   │   ├── contracts.py
│   │   ├── procurement.py
│   │   ├── quality.py
│   │   ├── maintenance.py
│   │   ├── workforce.py
│   │   ├── finance.py
│   │   └── documents.py
│   │
│   ├── simulation/
│   │   ├── clock.py
│   │   ├── event_runner.py
│   │   ├── scenario_registry.py
│   │   └── reset_service.py
│   │
│   └── validation/
│       ├── referential_integrity.py
│       ├── business_rules.py
│       └── document_validation.py
│
├── config/
│   ├── enterprise.yaml
│   ├── generation.yaml
│   └── scenarios/
│
├── migrations/
│
├── storage/
│   ├── contracts/
│   ├── invoices/
│   ├── quality/
│   ├── maintenance/
│   └── emails/
│
├── scripts/
│   ├── initialize.py
│   ├── seed.py
│   ├── reset.py
│   └── validate.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── api/
│   ├── documents/
│   ├── scenarios/
│   └── fixtures/
│
└── docs/
    ├── architecture.md
    ├── data_model.md
    ├── data_dictionary.csv
    ├── entity_relationships.md
    ├── business_workflows.md
    ├── scenario_catalog.md
    ├── api_reference.md
    └── validation_report.md
```

Treat this as a proposed structure. Avoid unnecessary abstractions and empty modules.

---

# 13. Data integrity and validation requirements

Use database constraints wherever possible.

| Validation category   | Examples                                                                                     |
| --------------------- | -------------------------------------------------------------------------------------------- |
| Referential integrity | All referenced suppliers, contracts, PO lines and materials exist                            |
| Temporal integrity    | Contractual applicability, delivery dates, invoice dates and settlement dates are consistent |
| Quantity integrity    | Receipt, accepted, rejected, returned and replacement quantities reconcile where applicable  |
| Financial integrity   | Invoice totals, payment allocations and credit amounts reconcile                             |
| Document integrity    | Documents match the corresponding enterprise records unless intentionally conflicting        |
| Version integrity     | Historical contracts and amendments remain available                                         |
| Scenario integrity    | Controlled events produce the intended source-system state                                   |
| Reproducibility       | Identical configuration and seed generate equivalent initial datasets                        |
| API integrity         | API responses reflect actual persisted records                                               |

Intentional business discrepancies must be distinguished from synthetic data generation defects.

For example:

- An invoice using the wrong contractual price is an intentional scenario.
- An invoice referencing a nonexistent supplier is an unintended data defect, unless explicitly designed as a controlled data-quality case.

---

# 14. Implementation sequence

Do not attempt to generate and implement the entire project in one unreviewed step.

| Phase | Work                                      | Completion condition                                             |
| ----- | ----------------------------------------- | ---------------------------------------------------------------- |
| 01    | Architecture and detailed database design | Data dictionary, ER relationships and scenario coverage reviewed |
| 02    | Project setup and database migrations     | Application and PostgreSQL start successfully                    |
| 03    | Reference data and contract generation    | Connected suppliers, plants, contracts and documents exist       |
| 04    | Goods vertical workflow                   | ERP, QMS and CLM produce a complete goods scenario               |
| 05    | Services vertical workflow                | EAM, WFM, ERP and CLM produce a complete services scenario       |
| 06    | Recovery vertical workflow                | Rebate, warranty, payment and settlement records exist           |
| 07    | API layer completion                      | All required source data is retrievable                          |
| 08    | Scenario runner                           | Time and transaction changes are reproducible                    |
| 09    | Dataset expansion                         | Configurable historical data and controlled scenarios exist      |
| 10    | Validation and packaging                  | Tests pass and setup instructions are verified                   |

Build complete vertical workflows early rather than creating dozens of empty tables and disconnected endpoints.

---

# 15. Mandatory acceptance criteria

The project is considered successfully completed only when the following conditions are demonstrated.

| ID   | Acceptance criterion                                                             |
| ---- | -------------------------------------------------------------------------------- |
| AC01 | Environment starts through documented local setup                                |
| AC02 | PostgreSQL migrations execute successfully                                       |
| AC03 | Data generator produces a reproducible dataset                                   |
| AC04 | All six enterprise domains contain interconnected records                        |
| AC05 | Goods workflow is traceable from contract to payment                             |
| AC06 | Services workflow is traceable from contract to operational evidence and invoice |
| AC07 | Recovery workflow contains traceable claim and settlement records                |
| AC08 | Synthetic contracts and documents contain scenario-relevant business content     |
| AC09 | Source APIs support retrieval, filtering and pagination                          |
| AC10 | Incremental APIs expose new and updated source records                           |
| AC11 | Scenario runner modifies source-system records correctly                         |
| AC12 | Environment reset restores the expected source state                             |
| AC13 | Controlled scenarios match their fixture specifications                          |
| AC14 | Unintended referential and financial inconsistencies are detected                |
| AC15 | Source APIs do not expose precomputed SCC compliance findings                    |
| AC16 | No external paid service or AI dependency is required                            |
| AC17 | Automated unit, integration and scenario tests are executed                      |
| AC18 | Documentation reflects the actual implemented behaviour                          |

Do not claim that a capability is verified unless its validation has actually been executed.

---

# 16. Required deliverables

Provide:

1. Complete runnable source code.
2. PostgreSQL schema migrations.
3. Entity relationship diagrams.
4. Detailed data dictionary.
5. Configurable synthetic data generator.
6. Synthetic contracts and supporting documents.
7. Mock enterprise REST APIs.
8. Swagger/OpenAPI documentation.
9. Scenario runner and synthetic clock.
10. Controlled scenario catalog.
11. Separate test ground-truth fixtures.
12. Data validation scripts.
13. Automated test suite.
14. Docker Compose configuration.
15. Environment configuration template.
16. Local installation and execution guide.
17. Executed validation report.
18. Known limitations and deferred functionality.

At the end of each implementation phase, report:

- What was implemented.
- Which files were created or modified.
- Which tests were executed.
- Actual test results.
- Outstanding issues.
- Design decisions and deviations from the specification.

Inspect the existing repository before making changes. Preserve relevant working code and do not unnecessarily recreate it.

**Begin with Phase 01: architecture, detailed database design, entity relationships, data generation strategy and scenario mapping. Present these artifacts for review before proceeding with the full implementation.**
