> **Superseded Historical Reference:** `scc-handoff/` is the authoritative implementation baseline. This earlier Phase 01 document is preserved for context only and is superseded wherever it conflicts with `scc-handoff/`.

# Phase 01 — Controlled scenario catalog

Proposed source states and events; SCC calculations below are acceptance-oracle expectations only, never source API data. All values INR; independent fixture manifests will contain expected SCC outcomes outside normal runtime APIs. Scenarios G02/G03, S01/S02 and R01/R03 may share controlled storylines but must have independently reproducible checkpoints. Each scenario includes contract version/effective dates, supplier/plant IDs, transaction dates and linked documents; exact dates are fixture configuration, with chronological constraints and due dates explicit.

| ID | Initial source records and documents | Events and expected source outcomes | Oracle / control |
|---|---|---|---|
| G01 | Executed original 2,500 and effective amendment 2,400, PO and invoice 1,000 × 2,500, receipt, inspection and payment context | Record invoice and ordinary PO match passes; amended terms remain accessible | 100,000 potential, subject to applicability |
| G02 | Contract accepted-only terms; PO, receipt 1,000, inspection sample and disposition 950 accepted/50 rejected; invoice 1,000 × 2,500, quality report | Rejection and supplier notice persisted, invoice can be held or unpaid per fixture | 125,000 potential, not confirmed recovery |
| G03 | G02 plus request for 50 with deadline and original disposition link | Receive and inspect 20 replacement units, then remaining 30; preserve deadline and historical events | 75,000 then zero quantity difference; lateness separately testable. Reference proposes deadline 26 Dec and final 29 Dec: illustrative, subject to fixture date approval |
| G04 | Separate rejected-goods case plus ERP hold, amount and reason | Hold persists and protects relevant amount | Distinguish existing control from new benefit |
| G05 | Contract, PO, complete receipt/acceptance, invoice and payment plus documents | Complete normal lifecycle | No expected discrepancy |
| S01 | SOW/rate 500/hour; work order, service entry and invoice 880 hours, underlying approved evidence 848; completion report | Record approved entry and invoice independently of evidence | 16,000 potential |
| S02 | S01 baseline, with independently identifiable additional work | Add approved substitution 16 hours and authorized offsite 8 hours, with non-overlapping records and approval correspondence | 872 supported, 4,000 potential. SCC reference adds a 4,000 applied adjustment; proposed optional later checkpoint, not part of mandatory S02 until approved |
| S03 | SLA 98%, defined 700 operating hours; assets, work order and downtime evidence | Record 28 eligible downtime hours, 672 available; define interval union and exclusions | 96% availability; financial remedy only if document explicitly provides it |
| S04 | SOW, work order, approved time, entry, invoice and payment all agree | Complete normal lifecycle | No expected discrepancy |
| R01 | Rebate agreement defining retrospective 2%, eligible paid/invoiced basis and exclusions; 25m eligible spend; source claim and dated 300,000 settlement with applications | Retain outstanding claim and period evidence | 500,000 indicative entitlement, 200,000 potential outstanding; timing and claim status matter |
| R02 | 24-month warranty, asset acquisition and warranty certificate; failure at month 18, work order, component purchase and existing warranty actions | Record claim and correspondence with terms and dates | Applicability and remedy need review; do not assume purchase value recoverable |
| R03 | Source claim/approval 180,000 and settlement agreement 150,000, related correspondence and invoice/credit context | Apply 120,000 cash or applied credit with explicit instrument; remaining agreed balance 30,000 | Initial 200,000 potential is oracle context, not a source finding; no double counting |

Documents include contracts/amendments/SOW/SLA, purchase and invoice evidence, quality and maintenance reports, certificates, credit and supplier email as applicable. Missing or contradictory evidence and authorized exception variants must be controlled and documented separately. UC4 is deferred; no external feeds or external-data schema are required now.
