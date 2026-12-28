> **Superseded Historical Reference:** `scc-handoff/` is the authoritative implementation baseline. This earlier Phase 01 document is preserved for context only and is superseded wherever it conflicts with `scc-handoff/`.

# Phase 01 — Business workflows

Proposed source-system behavior, not SCC verification. Detailed scenario values are in [SCENARIO_CATALOG.md](SCENARIO_CATALOG.md).

## Goods
Executed agreement and amendment establish terms; buyer issues PO and delivery schedules. A receipt records physical quantity and date regardless of invoice arrival. QMS inspects samples and authorizes disposition of the lot quantity. Rejected goods may be returned and/or replaced; replacement requests refer to original decisions, subsequent deliveries and their own inspections. AP receives invoice, applies ordinary matching controls and may hold, approve or pay in parts. An ERP match passing does not establish contract compliance. Documents provide amendment, invoice, certificate, inspection and related correspondence. Exception approvals and partial deliveries are preserved.

## Services
SOW, rate card and SLA establish context. Asset event or schedule creates maintenance request and work order; assignments, tasks, attendance, recorded time, approved timesheet entries, authorized substitution/offsite work and completion are independent evidence. ERP service entry is a separate acceptance and can differ from underlying records; invoice and payment follow. Downtime is measured over an explicitly defined operating window; availability evidence and any contractual remedy remain separate. Attendance alone does not establish eligible billing. Milestone work is supported by a completion record and service entry, not assumed time sheets.

## Recovery and settlement
Commercial rebate terms, defined eligible transactions, historical invoices and payments, claim, agreement, credit and settlement are distinct. Warranty claim references asset, contract, failure, work order and purchased component; coverage and remedy must be supported by terms and actions. Approved claim ≠ agreed settlement ≠ credit issued ≠ economic realization. A credit applied to an invoice is a noncash settlement application; cash repayment is a separate payment. Never count both as independent realization for the same amount. Enterprise correspondence records source activity without creating SCC cases.

## Time, correction and control
Persist business dates independently from system update timestamps. An event may create a new source record, correction, approval or reversal; preserve history. Synthetic clock controls event time, not audit-clock identity. API change retrieval reports changes without exposing scenario ground truth. Deletion and reset semantics are defined in architecture. Financial and quantity checks protect internal consistency without preventing intentional supplier discrepancies.
