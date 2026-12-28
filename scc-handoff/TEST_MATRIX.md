# Mandatory verification matrix (agent writes executable tests)
Run package fixture check and server-side domain/integration tests; SQL query failures or rows in violation queries fail CI. Real PostgreSQL (not SQLite) required. UI tests need actual browser (Playwright or equivalent); if environment can't run, mark stage unverified. Run entire prior regression suite after changes. Source oracle intentionally not exposed via API/UI.

| Test | Stage | Expected |
|---|---|---|
| Fresh database upgrade | 01 | 001+002 apply on empty PG, no unresolved FKs, only mock schemas |
| Startup and health | 01 | UI/API reachable; no external services |
| Auth separation | 01 | missing 401, source admin write 403, normal source no private endpoints |
| Initial reset and reinitialize | 01 | exact canonical business rows/counts + immutable docs equivalent, audit timestamps may differ, epoch advances |
| Reset wrong confirmation/DB name/epoch | 01 | reject, DB untouched |
| Canonical G01 | 01 | CV-002 effective Dec1; stale CV-001 cited, quantity1000 × stale2500, public evidence render, difference100000 test-only |
| Template preview | 01 | actual PDF, no persisted document on preview |
| Document hash/path | 01 | download bytes hash matches, corrupted file fails, traversal rejected |
| FK/date/quantity validation | 01 | missing supplier, incompatible PO/item/currency, impossible sum reject; deliberate price drift allowed |
| Invoice math | 01 | line rounded Decimal, invoice total sum lines |
| UI real working | 01 | initialize, view contract, invoice, QMS and download PDF; no fake static values |
| Event invoice | 02 | once INV-1002 exists, line total2500000 and invoice PDF |
| Email | 02 | due +10m, exactly 1 EML, actual PDF attachment byte hash, no SMTP |
| Idempotency/failure | 02 | duplicate execute same output; rollback incomplete event; rerun safe |
| Replacement | 02 | 950 accepted → 970 →1000; implied unsupported125000→75000→0; original due unchanged, late history retained |
| Event time | 02 | no premature event; date Monotonic; pause/resume; due ordering; wrong epoch rejects |
| Services | 03 | WFM approved 848 initially, SES 880, billed 880×500; +24 evidence=>872 and test-only 4000. 106 entries valid, added dates/authorizations traceable |
| Invalid WFM | 03 | approval > entry or invalid assignment/resource/date/duplicate shift reject |
| Recovery | 04 | 2025 paid eligible 25m; new invoice excluded; already applied 300k; new claim200k approved180k agreed150k issued150k applied120k; test-only entitlement500k, agreed remainder30k, total unrealized80k |
| Invalid payment/credit | 04 | overapplication, wrong supplier, duplicate event reject without side effects |
| Configuration | 05 | validated custom run changes qty/prices/docs; invalid accepted qty, template missing protected placeholder, unsupported rule reject |
| Historical stability | 05 | config save no changes existing source records/docs; custom initialization explicit reset; contract version not modified |
| Incremental source API | 05 | ordered committed sequence, no misses after retry, pagination, reset 409 for old cursor |
| Persistent simulation | 05 | stop/restart retains clock, jobs, configs, idempotency; corrupt partial doc fails/reconcile |
| Background and supplemental stories | 06 | extra scenarios in DOMAIN_AND_SCENARIOS, original fixture amounts unchanged; report optional limits |

Agent tests should consume provided source_rows/doc recipes/fixtures but not compute outcome by querying oracle from server. Private oracle read only by test process. Use Decimal throughout; no comparisons on float rounding. Include failed-run diagnostics and actual commands in report. Root README shows one CLI setup path, app URL, test command and reset safety. Do not deliver blanket "all tests passed" without counts/commands.
