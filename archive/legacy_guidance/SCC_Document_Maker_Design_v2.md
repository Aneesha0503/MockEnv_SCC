# SCC Document Maker — Focused Engineering Design v2

## 1. Objective

Build a reusable, deterministic Document Maker for the SCC mock manufacturing environment. It must turn real business configurations into comprehensive, varied and internally consistent contracts, agreements and supporting enterprise documents using the two supplied libraries.

Use the existing unzipped libraries unchanged:

- `SCC_Contractual_Knowledge_Library_v0.2/`
- `SCC_Document_Template_Library_v0.1/`

This design replaces the earlier, more expansive Document Maker implementation specification. Build **only the Document Maker** now. The supplier journey engine, synthetic transaction population, triggers, email workflows and wider SCC product are separate subsequent work.

## 2. Position in the mock environment

```mermaid
flowchart TD
    TL[Template library] --> DM[Document Maker]
    KL[Contractual knowledge library] --> DM
    C[Enterprise and contract configurations] --> DM
    DM --> D[Generated contracts and supporting documents]
    C --> S[Synthetic data generator and business lifecycles]
    D --> S
    S --> E[Triggers and events]
    E -. Future document request with event data .-> DM
    E -. Future state updates .-> S
```

The Document Maker receives facts; it creates documents. The future simulator will use the same contractual facts to generate business transactions, then call the maker for supporting documents when events occur. The maker does not run those journeys or determine whether SCC detected a discrepancy.

## 3. Inputs and their responsibilities

| Input | What it provides |
|---|---|
| Template library | 82 original DOCX layouts across 51 document profiles: 47 contractual layouts / 26 profiles and 35 evidence layouts / 25 profiles. Fields, sections, repeated tables, formatting and layout variations. |
| Knowledge library | 36 obligation families, 37 semantic variants, 74 alternative wordings, 12 compatibility constraints, typed contractual parameters, evidence mappings and three example contract packs. Of the variants, 15 are pilot, 18 candidate and 4 deferred. |
| Business configuration | Buyer, supplier, sites, products, assets, service scope, contract term, commercial model, prices, billing basis, authorized terms, amendments, calendars and other applicable details. |
| Reusable content blocks | Detailed contract language, factual descriptions, definitions, narrative sections, administrative provisions and reference language authored during implementation. Store as part of the maker, not as another ZIP. |
| Event record (future) | For evidence documents, the actual PO, invoice, receipt, inspection, work order, credit or other record including its observed status, quantities and references. |

Use the actual library files. In knowledge root, read `02_knowledge/semantic_variants.json`, `selection_constraints.json`, `template_profiles.json`, `03_contract_packs/pilot_packs.json` and relevant evidence relationships. In template root, use `template_catalog.json`, the native DOCX files and JSON sidecars, `pilot_template_routing.json` and `tools/render_template.py`. The examples demonstrate binding; they are not the generation mechanism.

Do not blindly copy clauses from old family text, activate unverified candidates, or assume every template variant supports every commercial model. The knowledge library governs selected meaning. Templates govern presentation. Configuration supplies the facts.

## 4. Document generation engine

Implement a modular pipeline inside the existing mock project. Reuse its language/runtime and existing conventions where practical; Python is the recommended choice because the supplied native binder already uses python-docx.

```mermaid
flowchart LR
    A[Request and configuration] --> B[Document and template selection]
    B --> C[Clause and section selection]
    C --> D[Parameter and schedule binding]
    D --> E[Content composition]
    E --> F[Validation]
    F --> G[Native DOCX rendering]
    G --> H[PDF conversion]
    H --> I[Generated document and metadata]
```

### Core components

1. **Library loader:** loads/indexes actual template metadata, clause variants, document profiles and pilot routes; verifies identifiers, referenced files and markers.
2. **Selection engine:** determines compatible document profiles, template layouts, clauses, required sections and content blocks from configuration.
3. **Binding engine:** resolves typed parameters, scopes, effective dates, references and schedule rows from the same business facts.
4. **Composer:** turns selected terms and facts into an ordered set of substantial document sections, tables and annex references. Different documents have different purposes and content.
5. **Renderer:** translates the composed document into the supplied template's binding protocol, generates DOCX and converts that exact DOCX to PDF.
6. **Validator:** ensures contractual facts, clause coverage, document references and generated files are correct.

Keep these functions reusable. One new supplier, product or contract should be represented by configuration, not a new Python generator. New templates require a mapping and compatibility rule, not a rewritten renderer. Domain-specific functions for real business differences are appropriate; a separate hardcoded script for every document is not.

A simple public interface is sufficient:

```python
generate_contract_pack(config, seed=42)
generate_document(document_profile, config, seed=42)
render_evidence(document_profile, event_record, contract_context)
```

Names are illustrative. Return file paths, document identifiers, profile/layout, revision, issue/effective dates and the referenced business record. Internally retain the selected terms, bound parameters and source reference mapping for later simulation/testing. Do not expose that private mapping to SCC as extracted knowledge.

## 5. Rule system — essential engineering

Rules should be explicit, reusable and testable. Implement typed conditions and named functions, with configurable tables of eligibility and content choices. Do not rely on an LLM, a template heading, a random choice or a free-text prompt to decide business meaning. Do not build a complicated custom programming/rule language.

### 5.1 Selection and composition rules

| Rule | Required behavior |
|---|---|
| R01 Document applicability | Choose profile(s) from supplier relationship, domain and commercial model. Supply contracts, equipment purchases and service agreements are distinct. |
| R02 Contract pack | Include related instruments when applicable: framework, quality agreement, price/rate schedule, SLA, rebate, warranty, amendment. Do not create all documents for every supplier. |
| R03 Template compatibility | Select layouts only when their scope, required fields and tables can represent the chosen terms. A tiered rebate or milestone table cannot represent a simple threshold or hourly contract merely because both are agreements. |
| R04 Semantic maturity | Select supported pilot variants by default. An additional variant needs explicit applicability, parameters, compatible content, table mappings and tests before activation. |
| R05 Clause applicability | Select by commercial model, product/asset/site scope and agreed terms. A clause family is not automatically applicable to every document. |
| R06 Clause exclusivity | Mutually exclusive price bases, billing models, acceptance models, remedy triggers and rebate methods cannot coexist for the same population. |
| R07 Cross-clause dependency | Include approved supporting provisions, schedule data and referenced instruments where needed. No rebate settlement without defined rebate/settlement terms; no hourly billing without defined authorized rates and time eligibility. |
| R08 Required subjects | A contract must address its required subjects even when the DOCX marks sections optional. A master may reference an annex for detailed terms rather than duplicate them. |
| R09 Section relevance | Omit truly irrelevant optional sections and tables. Do not remove a required selected obligation to make a layout fit. |
| R10 Content selection | Compose all applicable reviewed blocks for the document subject, using the actual supplied facts; choose compatible alternatives for variation. No filler to meet a length target. |
| R11 Parameter binding | Bind every required parameter from configuration, selected semantic variant or explicitly defined derivation. Missing required facts fail with the missing field identified. |
| R12 Schedule binding | Build table rows from applicable canonical products, rates, roles, assets, milestones or other facts. Support one to many rows; preserve stable row identifiers, currency, UOM and scope. |
| R13 Wording variation | Choose among authorized wording alternatives for the same meaning after binding semantics. Changing wording/style must not change commercial behavior. |
| R14 Repeatable diversity | The same configuration and seed yield the same content choices. A new seed can choose compatible wording/layout alternatives; it cannot silently change agreed facts. |
| R15 Approval and reference | Use supplied fictional issuer, authority, status, issued/effective dates, parent/referenced document and revision. Never turn a pending or unknown state into approval. |

### 5.2 Explicit contractual consistency rules

Implement the knowledge library's selection constraints SEL01–SEL12, with appropriate model-specific checks. At minimum:

- **Price:** choose exactly one supported price basis per scope and period. A rate applies to the precise product/revision, plant, currency, UOM and basis date. Missing scope or equally ranked conflicting rates must fail instead of picking the latest.
- **Quantity and quality:** accepted-only billing excludes rejected/inspection-pending quantity. An approved deviation already included in accepted quantity cannot count twice. Model alternatives remain exclusive.
- **Replacement:** supplier responsibility, acknowledgment/approval trigger, completion definition, charge policy and deadline must agree with the selected remedy; do not combine free replacement with an incompatible allowed charge.
- **Certificate:** where required, use exact certificate type, batch/revision scope and acceptance gate.
- **Services:** hourly role/activity rate and work-date basis are distinct from fixed fee or milestone. Approved eligible time and exact minutes/60 must be consistent with agreed terms. No unauthorized premiums or automatically billable spares; staffing/grain and availability/grain must remain distinct.
- **Rebate:** one calculation method, spend basis, period, threshold/rate and discharge rule per scope; do not conflate retrospective with incremental, paid with ordered/invoiced spend, or credit issued with credit applied.
- **Warranty:** explicit start event, duration/boundary, covered causes, exclusions, notice and approved remedy; actual future commissioning cannot be represented as already completed in an earlier agreement. No automatic monetary claim unless agreed.
- **Amendment:** identify old and new row/term, scope, applicability basis and effective date. An amendment overrides only the targeted provision. Keep historic source contracts unchanged; survival after expiry must be explicit.
- **Value/date/unit consistency:** use Decimal for financial values and exact configured rounding, validate date intervals, currency/UOM and plant timezone where relevant. Do not invent conversions, fees, prices, due dates or payment terms.
- **Cross-document consistency:** buyer/supplier, product/site/asset, schedules, versions, term IDs and facts must agree across the pack. Refer to the actual governing instrument. Original documents must not contain later amendments.

The DOCX layout itself cannot enforce any of these meanings. The maker has to determine them before rendering.

### 5.3 Example of rules represented as configuration

The following is illustrative maker configuration, not a replacement for the supplied source schemas:

```yaml
profile: C01
commercial_model: FIXED_PRICE
price_basis: PO_ISSUE_DATE
eligible_layouts:
  - layout: C01-B
    requires: [product_revision, receiving_site, approved_price_rows]
clauses:
  - variant: GD01-V01
    section: price_applicability_event
    requires: [schedule_id, currency, price_uom]
sections:
  incorporation_and_scope:
    blocks: [pricing_scope, governing_schedule_reference]
  currency_and_units:
    blocks: [configured_price_units]
  approval_and_version_control:
    blocks: [original_validity, authorized_changes]
tables:
  schedule:
    source: original_price_rows
    columns:
      product_id: product_id
      part_revision: revision
      site_id: plant
      uom: uom
      unit_price: rate
      currency: currency
      valid_from: nominal_start
      valid_to: displayed_nominal_last_day
```

Use equivalent rule definitions across profiles. Keep common mappings for party fields, dates, approval fields, document IDs and references reusable. Use actual catalog field and section names. Validate required business facts before generating the render payload.

## 6. Content engineering: produce substantial contracts

The current one-page templates are **empty layouts**, not one-page completed contracts. They support multiple paragraphs per section and repeated schedule rows. A previous structural test of C01-B with 85 rows rendered five pages. That demonstrates pagination, not complete contractual content.

The key improvement is a rich content-block collection created during implementation. Do not populate every section with one sentence.

### Content structure

A reusable content block has an ID, applicable document profiles/sections, required facts, applicability conditions, paragraph text with named parameters and optional compatible wording alternatives. For example:

- Definition of the covered product, revision, receiving plant and scope register.
- Purchase order formation and references to governing price and quality schedules.
- Quality inspection procedure, evidence types, accepted/rejected/held disposition, authorized deviation and remedy workflow.
- Commercial schedules with units, basis events, applicability windows, exact change records and exclusions.
- Service scope and authorized activities, staffing, time records, acceptance, operating calendar, SLA exclusions and review.
- Rebate measurement, qualification exclusions, review, settlement timing and credit lifecycle.
- Equipment scope, commissioning evidence, warranty triggers, exclusions and remedy closure.
- Applicable definitions, notices, document hierarchy and other reviewed administrative provisions.

These blocks should contain complete, coherent paragraphs and be combined with selected knowledge clauses, rather than repetitive generic summaries. A block may add context and describe agreed processes; a new substantive obligation (payment term, liability cap, penalty, delivery commitment, governing law, etc.) requires explicit configuration/approved content. Do not invent consequential terms to increase length.

Use Antigravity's intelligence during development to author and review these reusable blocks from the available knowledge and document context. Runtime generation remains deterministic. No runtime LLM dependency is required.

### Document quality targets

| Document | Content and length guidance |
|---|---|
| Master supply or services agreement | Parties, definitions, scope, governing documents, ordering/work authorization, commercial arrangements, acceptance/evidence, quality/remedies, change and duration. Detailed configuration can naturally yield roughly 6–12 pages. |
| Quality assurance agreement | Specifications, lot records, inspections, certificate gates, disposition, deviations, rejection, replacement and applicable schedules. Roughly 4–8 pages where scope justifies. |
| Equipment agreement | Equipment register, installation, acceptance/commissioning, handover and warranty references. Roughly 5–10 pages for detailed scope. |
| Price/rate schedule | Scope, commercial basis, rate/applicability tables and authorization. One or multiple pages depending on the number of rows. |
| Amendments and operational records | Appropriate concise structure; a simple amendment, PO or invoice can legitimately be one or two pages. |

These are quality aspirations, not mandatory page-count rules. Depth comes from meaningful applicable terms, multiple sections, data-rich schedules and annexes. Don't expand every document with blank space, excessive headings or generic boilerplate. Review completed contracts for substance and readability, not simply length.

## 7. Use the existing templates correctly

The supplied catalog and binder already define the payload format:

```json
{
  "fields": {"document_id": "G-PRICE", "buyer_name": "Meridian Works"},
  "sections": {
    "incorporation_and_scope": ["First complete paragraph.", "Second complete paragraph."],
    "price_applicability_event": ["Bound selected clause."]
  },
  "tables": {
    "schedule": [
      {"product_id": "BRG-A100", "part_revision": "R2", "site_id": "PLANT-A", "uom": "EA",
       "unit_price": "2,500.00", "currency": "INR", "valid_from": "01 Jan 2026", "valid_to": "31 Dec 2026"}
    ]
  }
}
```

This partial payload is an illustration only; a real request must supply all required fields and columns. The engine produces payloads dynamically from facts; the user should not prepare complete payload files by hand for every document.

Follow actual marker/section/table protocol: replace scalar markers, expand standalone section markers into multiple styled paragraphs, clone table prototype rows, repeat headers, remove optional empty blocks and renumber headings. Reuse the supplied `render_template.py` implementation or improve it as needed. Convert the resulting editable Word document to PDF (e.g. LibreOffice headless in the existing local environment); do not recreate documents using a separate generic PDF text renderer. If native conversion is unavailable, report it rather than fabricate a substitute.

Make repeated tables and page flow readable; prevent clipping, split headers, dangling headings, signature-only pages where avoidable, unresolved markers and blank required sections. Existing layouts should be retained; if a required subject or complex schedule cannot be represented, first select a compatible layout, or add a narrowly scoped extension in the maker without overwriting the supplied library.

Use ordinary professional language and fictional business names. Preserve the user's requirement: no visible “mock”, “synthetic”, “dummy”, “fake”, “simulated” labels or test/answer IDs in the documents. Keep provenance in internal metadata; no real signatures or actual supplier communication.

## 8. Concrete initial contract pack behavior

Use the provided three pilot packs to validate the engine, then demonstrate generation with changed configurations.

| Pack | Initial document routes from supplied library |
|---|---|
| Goods | G-MSA → G01-C, G-QAA → G06-B, G-PRICE → C01-B, G-AMEND → L01-B, G-REBATE → C03-B |
| Services | S-MSA → S01-B, S-SOW → S02-B, S-NCAMC → S05-B, S-RATE → C02-B, S-SLA → S03-B |
| Equipment | W-PURCHASE → G05-B (proposed), W-WARRANTY → C05-B |

Routes are reference examples, not hardcoded document writers. A blueprint/profile-and-model mapping should generate the same types for other suppliers, with stable new references. Supplement missing non-commercial facts (descriptions, fictional identities, inspection plan, approved world catalog etc.) explicitly. The source equipment G05-B requires milestone fees and deliverables not supplied by the pilot knowledge pack; do not invent them. Use a compatible alternative such as G05-A if the equipment facts satisfy it and document the route change, otherwise report the missing contractual input.

**Goods example:** original 2026 price schedule is INR 2,500/EA; a scoped July 1 amendment sets INR 2,400/EA on PO issue date. The original January PDF still shows its original year-long terms and not the future amendment. June 30 orders keep 2,500; July 1 orders use 2,400. Other product/site rows remain unchanged. The annual rebate uses INR 20 million eligible net paid spend threshold and 2% retrospective rebate, settlement by January 30 2027 via applied credit. Keep facts consistent across the master, quality, price, amendment and rebate instruments.

Build and test generic selection/composition beyond those exact examples. For other profiles in the 26-contract catalog, add compatible mappings and reviewed content blocks as their required semantics and inputs become available. Do not report all 26 as fully implemented simply because all layouts load. Record remaining missing facts or unverified semantic models.

## 9. Supporting document generation later

The same engine should accept typed event records for the 25 supporting-document profiles: PO, ASN, receipt, inspection, material certificate, NCR, deviation, replacement, invoice, payment/credit, work order, service report, timesheet, SLA report, warranty claim and related records. Map the real record to a compatible DOCX template. Respect its actual status and references.

For example, an invoice event containing 1,000 units at an incorrect billed rate of INR 2,500 must produce that invoice, even if the contract rate is INR 2,400. The maker must not correct the invoice to the expected rate or label it noncompliant. SCC will independently assess it.

At this stage demonstrate that the evidence-rendering interface works with representative input records. Designing journey rules, invoking real events, generating historical data and email threads are separate future tasks. No existing SCC source schema or workflow rewrite is needed for the maker.

## 10. Implementation and acceptance

Implement in one focused effort, first proving the complete goods pack and then the service/equipment and other compatible profiles. No need for separate infrastructure or a new application. Keep the maker independently callable by the existing mock environment.

A successful implementation must demonstrate:

1. Read both unzipped libraries and run their supplied verification scripts. All 82 layouts structurally bind; report separately which have business-ready mappings.
2. Generate the connected goods, service and equipment contract documents when their required facts are supplied, including actual DOCX and valid PDF. Report any blocked contract or unsupported model explicitly.
3. Build a reusable content collection and rule definitions, not copies of eight filled example payloads. Complete contracts must contain detailed applicable sections, linked schedules, substantive prose and correct references.
4. Generate at least two genuinely different configurations without modifying engine code (different suppliers, multiple product/site/rate rows and parameters). Show meaningful content and layout variation with controlled seeds.
5. Validate incompatible rules, missing parameters, unknown UOM/currency, conflicting rates, incorrect references and original-vs-amended validity boundaries. No future amendment in a historical document. Same meaning under alternate wording/layout.
6. Review actual multi-page PDF output and a 50–100-row commercial schedule. Check every paragraph/row and required clause is readable, no broken formatting/unresolved placeholders, and original documents do not change when amendments are made.
7. Generate representative evidence records, including an invoice whose observed facts differ from contractual terms, without silently altering its values.
8. Leave callable generation functions and a short run guide with business configuration examples, rule/content extension instructions, output samples and actual test results.

Do not generate the entire enterprise history, introduce runtime AI infrastructure, or rebuild unrelated components. Do not claim quality or legal validity simply because the render succeeds. The completed documents are for the fictional mock environment. The aim is a maintainable, realistic document-generation engine that can be reused when we design the other modules.
