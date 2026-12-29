# SCC v4 Scenario Coverage & Architecture Decision Register

**Status:** Design validation artefact. Scenarios are synthetic design tests, not customer facts.

## A. Scenario catalogue
| ID | Scenario | Model coverage | Expected outcome | Priority |
|---|---|---|---|---|
| C01 | Contract price amendment mismatch | Contract authority + amendment change set + effective-dated price terms + PO/invoice line correlation | Compare invoice/PO rate with executed contract position effective on transaction date; ignore unsigned draft as binding; preserve disputed conflicts. | Critical |
| G02 | Warranty replacement incorrectly charged | Warranty terms + claim + replacement request/receipt + commercial links + invoice/credit | Determine coverage and remedy; detect duplicate charge for covered replacement; require evidence and human review where coverage ambiguous. | Critical |
| S07 | Preventive maintenance billed but not completed | PM schedule/tasks + work order + task results + technical acceptance + service entry/invoice | Compare billed service period and tasks with completed, evidenced and accepted work; technical completion is not automatically contractual acceptance. | Critical |
| A01 | Supplier credit not received | Credit entitlement + deadlines + credit note lifecycle + application + recovery events | Track entitlement through requested, issued, received, posted, accepted and applied; alert on overdue or partial recovery. | Critical |
| E03 | Unsupported tariff surcharge | Classification + origin + destination + tariff measure + valuation + invoice charge + source version | Recalculate applicable duty/measure using effective date and provenance; compare pass-through rights and actual charge. | Critical |
| E04 | Incorrect FX adjustment | FX source/rate set + fixing date/type + formula + precision/rounding + invoice/contract terms | Reproduce calculation using contractually allowed source/date/rate type and approved rounding; preserve inputs. | Critical |
| E01 | Sanctions exposure | Screening sources/list versions + identifiers/aliases + ownership relationships + match review + exposure graph | Screen suppliers and relevant parties; flag potential matches for human review; map exposed contracts, sites, POs, invoices and payments. | Critical |
| G03 | Goods short delivery / acceptance discrepancy | PO schedules + ASN/delivery + GRN accepted/rejected quantities + invoice lines | Detect billed quantity above accepted quantity, split deliveries, returns and tolerance rules. | High |
| S03 | Service SLA breach | Service terms + service entries + service events + response/resolution timestamps | Evaluate SLA windows using site calendars, pauses/exclusions and evidence-backed service timestamps. | High |
| Q02 | Quality certificate expired or out of scope | Supplier site approvals + certificate scope/validity + PO/receipt/program | Detect purchase/receipt exposure where certification is expired, revoked or not applicable to site/product/program. | High |
| L02 | Supplier delivery delay across multiple plants | Contract delivery terms + PO schedules + delivery events + site calendars + monitoring | Monitor milestone deviations, quantify affected sites/programs and create grouped cases. | High |
| M01 | Maintenance invoice unsupported by asset/work evidence | Asset + PM plan + work order operations + task results + acceptance + invoice | Verify work, labour, parts and service period against contracted scope and asset evidence. | High |
| A03 | Amendment signed by unauthorised party | Party roles + amendment signatories + approval matrix + delegation of authority | Validate signature/approval authority, entity identity, execution evidence and effective date before activating changes. | Critical |
| R02 | Supplier parent/related-party risk affects subsidiary exposure | Supplier legal entities + relationship graph + screening/ownership + contract/site exposures | Propagate reviewed risk events to related entities and quantify affected commercial exposure without assuming all affiliates are identical. | High |

## B. Additional cross-cutting validation scenarios
| ID | Validation | Expected invariant |
|---|---|---|
| X01 | Supplier group with 4 legal entities across 3 countries and 12 sites | Supplier group, legal entity and site identities remain distinct; approvals scoped to site/category/buyer |
| X02 | Supplier serves 5 buyer legal entities and 40 plants | Buyer relationship and contract scope are many-to-many and effective-dated |
| X03 | Goods + installation + maintenance in one agreement | Goods and service lines share contract but retain distinct fulfilment and acceptance evidence |
| X04 | 4 contracts per supplier; 6 amendments on one contract | No artificial supplier-contract cardinality cap; amendment history is complete and ordered |
| X05 | Executed amendment effective mid-month; invoice spans effective boundary | Price resolution is date-aware and line/period allocation is reproducible |
| X06 | Draft unsigned amendment conflicts with executed version | Draft remains visible; enforceable terms do not change without approved authority resolution |
| X07 | Source ERP supplier IDs differ across regions | Mapping preserves source IDs and maps to one reviewed canonical supplier where justified |
| X08 | Duplicate webhook, late event and source replay | Idempotency and event ordering prevent duplicate business effects; replay is auditable |
| X09 | Cross-tenant ID is injected into relationship | Composite constraints/RLS deny access and reject invalid cross-tenant link |
| X10 | Sanctions potential match on common name only | No automatic guilt determination; human review and identifier evidence required |
| X11 | FX provider republishes corrected rate | Original evaluation remains reproducible; re-evaluation creates a new versioned result |
| X12 | Contract document replaced in DMS | New immutable document version; prior extraction and evidence lineage retained |
| X13 | Site timezone and holiday calendar differ from HQ | Deadline/SLA calculations use scoped site/business calendar |
| X14 | Supplier category changes over time | Historical evaluation uses category assignment valid at evaluation time |
| X15 | Credit entitlement partly applied and balance overdue | Remaining entitlement balance and deadline are calculated without double counting |

## C. Decision register
| ID | Decision | Recommended design stance | Required owner / input | Status |
|---|---|---|---|---|
| D01 | Tenant deployment topology | Keep logical schema tenant-neutral; select shared/RLS, regional DB or hybrid after security/residency discovery | Enterprise security + architecture | Open |
| D02 | Supplier identity resolution | Canonical supplier group + legal entity + site; verified jurisdictional identifiers; human review for ambiguous merges | MDM/procurement | Open |
| D03 | Contract authority | Executed version + valid authority + effective dates + precedence + dispute status drive resolved terms | Legal + procurement | Open |
| D04 | Goods/services line model | Shared contract line with typed fulfilment submodels and hybrid bundles | Procurement + operations | Open |
| D05 | Amendment change representation | Immutable amendment plus typed change set; do not overwrite prior terms | Legal + CLM owner | Open |
| D06 | Global reference data | Govern country, currency, UOM, commodity, tax, Incoterms, tariff and language reference sets | Enterprise data office | Open |
| D07 | FX/tariff/sanctions providers | Use licensed/approved provider feeds with source version and calculation provenance | Finance + trade compliance | Open |
| D08 | Beneficial ownership / personal data | Store only lawful, necessary, source-attributed data; apply regional access and retention controls | Legal + privacy | Open |
| D09 | Document/object storage | Region-aware object storage, encryption/key ownership, malware scanning and legal hold | Security + infrastructure | Open |
| D10 | AI and extraction governance | Provider allowlist, data redaction, regional processing, confidence thresholds and human review | AI governance + security | Open |
| D11 | Event semantics | Versioned connector contract for cursor, event ordering, tombstones, replay and reconciliation | Integration architecture | Open |
| D12 | Analytics grain | Define PO/receipt/invoice/credit/payment facts and reconciliation to avoid duplicate spend | Finance + analytics | Open |
| D13 | Retention and deletion | Record-class retention, legal holds, regional rules and auditable disposal | Legal + records management | Open |
| D14 | Workflow engine | Select durable orchestration technology after case timer, retry, approval and recovery requirements are baselined | Platform architecture | Open |

## D. Exit criteria for logical schema sign-off
- [ ] Every business capability has an owning domain and canonical entities.
- [ ] Supplier group/legal entity/site and buyer organisation/legal entity/site cardinalities reviewed.
- [ ] Contract party/scope/line/pricing/delivery/quality/warranty/payment model reviewed for goods, services and hybrid.
- [ ] Amendment status, authority, signatures, partial changes, effective dating and supersession validated.
- [ ] All scenarios A01, C01, E01, E03, E04, G02 and S07 have end-to-end lineage.
- [ ] Cross-tenant composite key strategy and RLS policy design reviewed.
- [ ] Every critical polymorphic relationship has a typed enforcement strategy.
- [ ] Timezone, currency, UOM, FX, tariff and language semantics documented.
- [ ] Source ownership and connector contract agreed.
- [ ] Open decisions assigned to named stakeholder roles.
- [ ] Physical DDL generated only from the approved logical model and tested in disposable DB.
