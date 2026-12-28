> **Superseded Historical Reference:** `scc-handoff/` is the authoritative implementation baseline. This earlier Phase 01 document is preserved for context only and is superseded wherever it conflicts with `scc-handoff/`.

# Phase 01 — Synthetic data generation design

Proposed methodology; no data has been generated. Use a seeded deterministic PRNG and stable IDs derived from configuration, dataset version and business keys; pin generator version, locale, time zone and dependency versions. Sort inputs before draws, isolate per-entity streams so volume changes do not mutate controlled scenarios, and fix synthetic start clock. Reproducibility means equivalent canonical records and document content; metadata such as wall-clock execution time and PDF creation timestamps must be controlled or excluded from equivalence, with checksums computed on final bytes.

## Generation order
1. Reference currencies/UOM, company, plants, departments, cost centers and supplier identities.
2. Materials, services, assets, supplier records, agreements, versions, scope and document-only clauses; establish effective dates and signed documents.
3. Controlled scenario initial facts in reserved IDs and time windows, then independent background lifecycles: POs/schedules, receipts, inspections/dispositions, returns/replacements; work orders, assignments, attendance, time, completion and service entries.
4. Invoices/allocations, holds, payments, claims, credits and settlement applications; historical spend spans at least 12 months and has explicit eligibility, exclusions and cut-off.
5. Generate business documents from the same versioned source facts, then register files and links; deliberate conflict/missing evidence is configured in isolated scenarios and validated as such.
6. Validate graph, accounting and chronology; initialize event schedule and isolated oracle; publish only source facts through APIs.

Background volume ranges from the specification are configuration targets, not guaranteed counts. Scenario records and dependent aggregates are reserved; background events cannot alter their supplier/contract/period or settlement population unless explicitly included. No source field indicates outcome or scenario membership.

## Consistency rules
Use Decimal throughout and model line rounding, currencies and UOM as in the data model. Enforce invoice sum = rounded lines, payment and credit application totals ≤ available values and no duplicate economic settlement. Reject mismatched currency/UOM absent explicit conversion. Eligible spend uses specified paid/invoiced basis, period, exclusions, returns and credit treatment; freeze R01 population and define source evidence, never publish calculated SCC entitlement. Reconcile receipt dispositions without treating inspection samples as accepted lot quantity; replacements are counted only after their own acceptance. Work entries, approvals and allocations have explicit date, resource, duration and scope; avoid overlap/double counting. Preserve invoice-before-receipt as allowed. Execution, effective and transaction dates have separate meanings; support amendments and explicitly controlled conflicting evidence.

Seed manifest and validation report are administrative/test artifacts, not source business documents. Checks include FK and source ID, quantities, amount reconciliation, ordered events, contract version applicability where known, document-content comparisons, no leaked oracle, replay idempotency and reset equivalence. Incomplete or conflicting business evidence is valid when explicitly specified in the isolated fixture; dangling keys or accidental arithmetic errors are defects. Repeated independent seed runs and changed-volume runs should be compared in automated tests.
