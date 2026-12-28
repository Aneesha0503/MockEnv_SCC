# Canonical contract knowledge contract

## Conceptual model
```
Supplier + buying organization + plant
   └─ Contract pack (scope and term)
       ├─ Document versions (master, schedule, annex, amendment)
       │   └─ Clause instance = semantic variant + explicit parameters + selected wording + scope
       ├─ Effective price / rate / quality / SLA / rebate / warranty schedules
       └─ Ground-truth obligations (internal to mock only)
                ↓ derive scenarios and source data
         ERP / QMS / EAM / workforce / documents
                ↓ independently ingest and extract
        SCC product (must not receive hidden ground truth)
```

### Necessary contract identity
Every document version owns a stable document ID, template type, parent/related version, approval status, effective interval and scope. An amendment refers to affected clause or schedule row, exact applicability event, old and new values. A normalized obligation instance refers to a source clause and source schedule row and preserves variant identity, parameters, evaluation scope, effective dates, survival and explicit exceptions. Do not use a document or supplier name as a join key. For the mock model, all examples are fictional and approved only for fixture purposes.

### Scope and temporal resolution
Use a half-open effective interval [effective_from, effective_to_exclusive). Determine applicable date from the selected variant: e.g. PO issue date, receipt date or actual service date. A version must be authorized and known as of the assessment. A scoped prospective amendment does not revise old orders or other rows. Only an explicit approved historical adjustment may alter the treatment of prior periods and then through a separate correction/true-up (not in the pilot). Preserve event time and data ingestion time as separate facts. Dates use plant timezone for local contractual deadlines; a due date is inclusive through its local day. Coverage ends at an expressly defined boundary. Exact timestamp/calendar/period semantics must be configured if distinct.

### Scope conflicts and incompatible terms
Validate selection_constraints.json before rendering. Do not choose variant semantics randomly or combine mutually exclusive billing, acceptance, warranty or rebate models. If multiple equally ranked active rows conflict, mark unresolved and stop. Real contract precedence differs; the pilot packs use explicitly enumerated scope-specific edges. A clause or schedule remains applicable only for the exact product/site/service and validity window. Financial and nonfinancial remedies that survive expiry must be explicitly carried forward.

### Decimal, quantities and rounding
Fixture currency is INR. Currency amounts and rates are represented as decimal strings, not binary floats. Use exact Decimal; compare unrounded rates and metrics at configured precision; round monetary output to paise once using ROUND_HALF_UP for these mock examples (not a universal contractual practice). Store currency and UOM alongside rates and quantities. Cross-currency and nontrivial UOM conversions are deferred until approved conversion rules exist. Time-based examples calculate exact net approved minutes / 60, no hidden quarter-hour rounding. Invoice charge components separate tax, freight and net service/goods price. Unapproved extra charges must be independently classified. The sample tests normalize values first.

### Evidence quality and outcome states
- NOT_APPLICABLE: contract or billing scope does not call for this rule.
- INSUFFICIENT_EVIDENCE / NEEDS_REVIEW: missing/ambiguous or conflicting facts; no confirmed liability.
- NOT_EVALUABLE / DATA_ERROR: calculation undefined, mismatched units or invalid input.
- PROVISIONAL: initial potential difference or accrued estimate; may change with additional evidence.
- PASS / FAIL: comparison under a complete selected rule; FAIL denotes a discrepancy, not supplier liability or savings.
- OPEN / OVERDUE / CLOSED_LATE: obligation fulfillment lifecycle, which is independent of monetary recovery.
- CALCULATED_ENTITLEMENT / CANDIDATE_ELIGIBLE: result still requires appropriate authorized review.
- APPROVED_CLAIM, AGREED_SETTLEMENT, POSTED_CREDIT, APPLIED_CREDIT, REALIZED_RECOVERY: separate states in future SCC product. A posted but unapplied credit cannot be counted as realized. Reversals reopen affected state. Existing ERP protection must be recognized separately.

### Avoid double counting monetary findings
Price and quantity checks can reference one invoice line. For a fully supported transaction basis where eligible qty <= billed qty, the reconciled candidate total is billed_qty × billed_rate − eligible_qty × correct_rate, floored at zero for excess. Attribute rate variance on eligible billed units and unsupported qty at billed rate (or another disjoint decomposition) rather than summing two full-quantity findings. If price and quantity occur in separate scenario fixtures, do not aggregate them as one event. CHK-08/09 can overlap the same time allocation and likewise cannot yield two recoveries. Offsets must be assigned to the exact same financial entitlement, claim and line, using unique allocations. Different approved remedies are not additive by default.

### Evidence adapter boundary
evidence_relationships.json lists logical joins and extensions needed beyond the first draft enterprise forms. These are proposed data needs, not a database schema migration. Raw receipt/inspection/time/settlement allocations must be derived and checked before passing normalized values to calculation fixtures. Missing evidence must not be silently converted to zero. The verification script tests normalized arithmetic/status and a few document composition invariants; it cannot prove real system matching or legal correctness.
