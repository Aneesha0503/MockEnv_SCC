# SCC Contractual Knowledge Library — v0.2

**Purpose:** turn the v0.1 research corpus into an engineering input for a realistic, repeatable Supplier Contract Control mock environment. This is a synthetic, generator-ready specification, not an executed contract, a production rules engine or legal advice.

## Deliverables

| Location | Contents and intended use |
|---|---|
| 01_research_validation | 18 trace anchors to specific source clauses or sections, with interpretation and limitations. |
| 02_knowledge | 36 obligation families (20 refined, 16 retained for later work); 37 semantic variants with 74 originally authored alternative wordings; 26 candidate document profiles; 15 P0 and 5 P1 check specifications; 12 selection constraints; knowledge data-model and evaluation contract. |
| 03_contract_packs | Three internally connected fictional supplier contract packs, 16 selected clause instances, concrete parameters, schedules and effective dates. JSON is canonical; Markdown renders selected clauses, not full instruments. |
| 04_evidence_mapping | 16 logical relationships connecting contractual facts to enterprise records, including required schema extensions, key/grain requirements and evidence limitations. |
| 05_validation | 53 manually specified expected-outcome cases, runnable reference fixture verifier, result summary and 15 future adapter acceptance cases. |
| 06_reference | Hash and reference to the earlier v0.1 corpus (25 archived reference files, 26 draft templates and 25 supporting form templates). Keep that archive alongside this one. Online-only references are not archived. |

## How the generator should use this library

1. Choose a compatible supplier, contract profile, scope and commercial model.
2. Select semantic variants according to applicability, dependencies, exclusions and document precedence.
3. Bind canonical typed parameters and generate schedules, versions and approved amendments. Clause wording is selected only after meaning is fixed.
4. Render the full documents using v0.1 template structures and the selected original wording. Carry stable IDs in a separate ground-truth manifest; do not expose the expected outcome labels to SCC.
5. Simulate compatible procurement, maintenance, invoicing, inspection, credit and claim lifecycles using the same bound facts. Preserve approval states, missing records and effective-date boundaries.
6. Evaluate SCC against independently authored expected outcomes. Test actual relational joins and document extraction separately from the reference arithmetic.

The original source clauses informed business patterns; the clause alternatives here are newly authored. Pilot prices, dates, rates, thresholds, suppliers and policy choices are fictional; they are not claims about real contracts or industry-standard thresholds. Never treat the wording alternatives as legally validated equivalents.

## Pilot packs and why they matter

- **PK-GOODS:** component purchase with scoped July rate amendment, quality acceptance, batch documentation, replacement and annual rebate. Exercises price applicability, invoice quantities, quality evidence and supplier compensation.
- **PK-SERVICE:** hourly maintenance with role rates, accepted time, qualified staffing and monthly availability. Exercises service evidence, rates, billed hours, duplicate time, staffing and SLA measurement. Hourly support is not interchangeable with a fixed-fee comprehensive maintenance plan.
- **PK-EQUIPMENT:** equipment purchase, commissioning-triggered warranty and approved repair/replacement. Exercises coverage, exclusions, notice and remedy closure; warranty can survive contract expiry. Monetary settlement is not automatic.

These are recommended initial pilots, not finalized user-approved commercial policies. The remaining profiles and variants should be expanded only when the generator and evidence adapters are proven. Variant maturity labels distinguish 15 pilot variants, 18 unverified candidates and 4 deferred variants.

## Validation and limits

Run from the extracted root:

    python 05_validation/verify_fixtures.py

The verification summary records 53/53 normalized fixtures passing, exercising 15 P0 check IDs. This establishes consistency of selected reference calculations and statuses, structural references and date-boundary examples. It does **not** prove production SCC logic, semantic equivalence, end-to-end database joins, extraction, legal enforceability, or realistic lifecycle simulation. The 15 adapter acceptance cases remain unexecuted. The conservative duplicate-hour rule returns a normalized lower bound rather than asserting the full financial value of overlapping or capacity-excess hours, pending interval-level reconciliation. A discrepancy or calculated amount does not establish entitlement or realized recovery.

## Next implementation gate

Approve or adjust the three pilot scopes; reconcile required fields with the mock system schemas; implement a deterministic clause/parameter and document assembler for those pilots first; validate complete rendered contracts against their independent ground truth; then generate linked business journeys and transactions and execute end-to-end acceptance tests. Do not mistake all 26 profiles for implemented document families.
