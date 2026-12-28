# Automotive business domain cut
Fictional Kaveri Auto Works, central assembly and powertrain plants. Three fictional suppliers, two goods items (brake caliper assembly EA, steel KG), one technician service HOUR. No vehicle BOM, manufacturing execution, inventory valuation, actual supplier names/communications or proprietary ERP UI. Synthetic data spans Jan 2025 to Dec 2026; simulator begins 2026-12-20T09:00:00Z.

## Golden stories (fixed fixture values)
| Story | Evidence chain | Expected private oracle (not source data) |
|---|---|---|
| G01 | CON-001 CV-001 2500 effective until Dec 1 exclusive; CV-002 executed Nov 25, effective Dec 1 at 2400. PO-1001 ordered Dec 3 using cited old version and 2500; 1000 receipt accepted, invoice 2500 x 1000. | Applicable CV-002; 100000 potential, no automatic liability. |
| G02/G03 | Separate plant CON-002 CV-003 price 2500, accepted-only terms and 10-day replacements. PO-1002 qty 1000, Dec 16 receipt/inspection 950/50; valid rejection notice Dec 16 due Dec 26. Invoice event Dec 20 1000 x 2500; replacement events Dec 20 20, Dec 29 30. | 125000 → 75000 → 0 unsupported quantity charge, 30 were late after deadline. Separate G01 avoids mixed pricing error. |
| S01/S02 | CON-003 CV-004 rate 500/hour; WO-001/asset, five onsite resources, 106 approved 8-hour entries = 848. ERP independently accepts SES-001 880 hours, invoice 440000. Add three approved historical entries: two substitute shifts and one offsite =24. | 16000 → 4000 potential, 872 approved vs 880 billed. Optional later correction 4000 (Stage 06). Attendance alone insufficient. |
| R01/R03 | CON-004 CV-005 retrospective paid-spend rebate 2%, 2025-01-01 inclusive to 2026-01-01 exclusive; 11 paid steel invoices 2m each + one 3m =25m. Separate 2m invoice Dec 2026 not eligible but open for offset. Existing 300k settled via applied credit. Later claim 200k approved 180k, agree 150k, issue 150k credit, apply 120k. | entitlement 500k, prior realized 300k, potential outstanding 200k (subject to existing claim and due), new agreed outstanding 30k, overall entitlement not yet realized 80k after application. Never count 150k and 120k as separate savings. |

See fixtures for full source rows, exact dates and events. For G02 intentionally use another contract at another plant priced INR 2500, not G01's 2400. Source metadata about a claim is an enterprise claim, not generated SCC finding.

## Deferred Stage 06 (report, don't silently omit)
- G04: distinct PO eligible price, reject 50 x 2500; ERP already holds 125k. Create invoice hold, no payment of held portion; existing protection not incremental benefit.
- G05: price, accepted and billed qty agree, paid; clean lifecycle.
- S02 later: apply 4000 credit after evidence update; source credit note and application separate.
- S03: SLA target 98%, applicable operating window 700 hours; 28 downtime hours union, actual 96%, no financial remedy unless explicit. Optional migration supports evidence.
- S04: services valid hours/rate (40 x 500 approved, accepted, billed, paid 20000).
- R02: 24-month warranty from commissioning, failure 18 months later. Link original acquisition PO, asset, work order, warranty document, replacement acquisition, claim if any. Replacement purchase not automatically recoverable. Optional migration adds linkage.
- Add intentional incomplete/conflicting document evidence as explicit optional tests; never break FKs accidentally.
- Background transactions generated from same services, not independent random inserts. Use separate suppliers/contracts/periods outside controlled aggregates. Target 5–10 suppliers/20–50 POs if time permits, configurable. No volume claim without tested output.
- UC4 deferred entirely. Preserve currency/date and source extension.

Grain: PO/invoice headers with lines; one invoice belongs to one PO, each line references one PO line, services link one service entry. Multiple invoices/receipts per PO allowed; no arbitrary many-to-many receipt billing in first scope. Goods actual evidence is accepted receipt aggregate at PO line. One disposition per receipt. Replacements own receipts/inspections. Approval one per time entry, late evidence appended. Credit and payment application separate. Contract versions immutable terms; close prior effective-to on new amendment. Compact simulator, not production accounting schema.
