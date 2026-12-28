> **Superseded Historical Reference:** `scc-handoff/` is the authoritative implementation baseline. This earlier Phase 01 document is preserved for context only and is superseded wherever it conflicts with `scc-handoff/`.

# Phase 01 — Entity relationships

Proposed relationships; PK/FK and column definitions are in the data dictionary. Crow's feet indicate cardinality, not business compliance.

```mermaid
erDiagram
 SUPPLIER ||--o{ CONTRACT : signs
 CONTRACT ||--o{ CONTRACT_VERSION : has
 CONTRACT ||--o{ PURCHASE_ORDER : cited_by
 PURCHASE_ORDER ||--|{ PO_LINE : contains
 PO_LINE ||--o{ SCHEDULE : schedules
 PO_LINE ||--o{ RECEIPT_LINE : received_as
 RECEIPT_LINE ||--o{ INSPECTION_LOT : inspected
 INSPECTION_LOT ||--o{ DISPOSITION : decides
 DISPOSITION ||--o{ REPLACEMENT_REQUEST : motivates
 REPLACEMENT_REQUEST ||--o{ REPLACEMENT_FULFILLMENT : fulfilled_by
 RECEIPT_LINE ||--o{ REPLACEMENT_FULFILLMENT : delivers
 PURCHASE_ORDER ||--o{ INVOICE : referenced_by
 INVOICE ||--|{ INVOICE_LINE : contains
 INVOICE_LINE ||--o{ INVOICE_ALLOCATION : allocates
 INVOICE ||--o{ PAYMENT_ALLOCATION : paid_by
 PAYMENT ||--o{ PAYMENT_ALLOCATION : applies
```

```mermaid
erDiagram
 ASSET ||--o{ WORK_ORDER : maintained_by
 WORK_ORDER ||--o{ TASK : includes
 WORK_ORDER ||--o{ COMPLETION : completed_by
 WORK_ORDER ||--o{ RESOURCE_ASSIGNMENT : staffed_by
 RESOURCE ||--o{ RESOURCE_ASSIGNMENT : assigned
 RESOURCE_ASSIGNMENT ||--o{ ATTENDANCE : attends
 RESOURCE_ASSIGNMENT ||--o{ TIMESHEET_ENTRY : records
 TIMESHEET_ENTRY ||--o{ TIMESHEET_APPROVAL : reviewed
 COMPLETION ||--o{ SERVICE_ENTRY_LINE : supports
 PO_LINE ||--o{ SERVICE_ENTRY_LINE : authorizes
 SERVICE_ENTRY ||--|{ SERVICE_ENTRY_LINE : contains
```

```mermaid
erDiagram
 CONTRACT_VERSION ||--o{ REBATE_TERM : includes
 REBATE_PROGRAM ||--o{ CLAIM : generates
 CLAIM ||--o{ SETTLEMENT : agreed
 SETTLEMENT ||--o{ SETTLEMENT_APPLICATION : realized_by
 PAYMENT ||--o{ SETTLEMENT_APPLICATION : cash
 CREDIT_NOTE ||--o{ SETTLEMENT_APPLICATION : credit
 DOCUMENT ||--|{ DOCUMENT_VERSION : has
 DOCUMENT_VERSION ||--o{ DOCUMENT_LINK : supports
 EMAIL ||--o{ EMAIL_ATTACHMENT : contains
 DOCUMENT_VERSION ||--o{ EMAIL_ATTACHMENT : attached
```

An invoice allocation identifies exactly one PO line, receipt line or service-entry line; its PO context must agree with the invoice and supplier. DMS links have exactly one explicit target. See data model for allocation and history invariants; ER diagrams intentionally omit reference and administrative tables.
