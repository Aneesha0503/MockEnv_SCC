# SCC Canonical Data Schema v4.0

**Status:** Proposed logical design for ideation and architecture finalization. Not physical DDL. No development, migration, live integration or ingestion is authorized by this document.

## 1. Design scope

Customer-neutral canonical schema for a US-headquartered global automobile manufacturer operating across multiple geographies, legal entities, business units, plants, warehouses, R&D centres, service centres and corporate offices. Planning envelope: 10,000+ suppliers, 30,000+ contracts (at least three per supplier in the baseline synthetic scenario), 30+ countries, 50+ buyer legal entities and 200+ sites. These are planning targets, not hard limits.

The former Kaveri/KAW name is retired. ApexERP, ApexDMS, ApexQMS and ApexMail are fictional reference source providers only. The model must support customer-selected ERP, CLM, QMS, EAM/CMMS, procurement, finance, trade, risk, DMS and email platforms.

## 2. Non-negotiable modelling rules

1. `tenant_id` is the security boundary; geography, legal entity, business unit and site are business scopes, not tenant boundaries.
2. Distinguish global supplier group, supplier legal entity and supplier site. Supplier categories are many-to-many; capabilities and certifications are separately modelled.
3. Distinguish buyer legal entity, business unit, site, cost centre and procurement category.
4. Contract identity is stable; versions are immutable snapshots; amendments are first-class governed change sets. Draft, unsigned, rejected, disputed, executed and superseded states must be preserved.
5. A contract may have multiple parties, scopes, sites, buyer entities, supplier entities, product programmes and commercial lines. Lines support goods, services and hybrid deliverables.
6. Contractual authority is separate from extracted text. An unsigned draft must not silently supersede an executed agreement.
7. All material terms, approvals, prices, rates, supplier approvals, classifications, FX rates and rules are effective-dated and historically reproducible.
8. Source systems remain authoritative for operational transactions. SCC stores source identity, version, hash, ingestion lineage and normalized/canonical projections.
9. AI can assist extraction, classification, entity matching and explanation. Deterministic, versioned rules calculate contractual and financial outcomes. Human review handles ambiguous authority, high-risk matches and material exceptions.
10. Every finding and recovery must trace to source records, documents, evidence versions, obligation versions, rules, calculation inputs and reviewer decisions.
11. Cross-tenant references must be impossible by construction: use composite tenant-aware keys/FKs or equivalent database-enforced constraints, plus RLS and least-privilege grants.
12. Avoid unconstrained polymorphic references for critical relationships. Where polymorphism is unavoidable, enforce typed target registries or domain-specific link tables.

## 3. Logical domain map

| Domain | Responsibility |
|---|---|
| platform | Tenant, identity, RBAC/ABAC, audit, retention and legal holds |
| organisation | Corporate hierarchy, legal entities, geographies, sites and calendars |
| supplier | Supplier group/legal entity/site, classifications, capabilities, approvals and risk |
| integration | Connector instances, source records, events, cursors, jobs and provenance |
| mapping | Canonical identity, source links, match decisions and reference mappings |
| document | Immutable documents, extraction, clauses, facts, authority and processing lineage |
| contract | Agreements, parties, versions, scope, commercial terms, amendments and authority |
| commercial | Goods/services catalogues, commodities, programs, schedules and pricing indices |
| procurement | PR/PO, schedules, goods receipts, service entries, deliveries and returns |
| quality | Inspections, NCR, CAPA, certificates, warranty and replacements |
| maintenance | Assets, PM plans, work orders, task evidence and acceptance |
| finance | Invoices, credit/debit notes, entitlements, recovery, payments and FX |
| trade | Classification, origin, tariff measures, customs valuation and trade assessments |
| risk | Sanctions/watchlist sources, subjects, screening, ownership and exposure |
| obligation | Canonical obligations, versions, scope, triggers, deadlines and evidence requirements |
| evidence | Evidence versions, links, assessments, conflicts and provenance |
| assurance | Deterministic evaluations, findings, cases, approvals, SLA and corrective actions |
| communication | Supplier channels, threads, messages, templates and delivery events |
| monitoring | Event subscriptions, change impact, alerts and renewal/deadline monitoring |
| configuration | Versioned rules, tolerances, KPI definitions, workflows and approval matrices |
| analytics | Governed metrics, spend facts, scorecards, reports and lineage |

## 4. Canonical table catalogue

The following catalogue is the logical entity inventory. Attributes shown are key design attributes, not exhaustive column-level definitions. All tenant-owned records inherit tenant scope directly or through a tenant-owned parent, and all references must be tenant-safe.

### platform

| Table | Purpose | Key logical attributes |
|---|---|---|
| `tenants` | Customer security and commercial boundary | tenant_key, name, status, residency_policy_id |
| `tenant_regions` | Permitted data residency and processing regions | tenant_id, region_code, purpose, status |
| `users` | Human identities mapped to enterprise identity providers | tenant_id, external_subject, email, status |
| `groups` | Role-bearing user groups | tenant_id, group_key, name |
| `roles` | Tenant-defined and platform-defined roles | tenant_id, role_key, scope_type |
| `permissions` | Atomic permissions | permission_key, resource, action |
| `group_memberships` | User-to-group membership with validity | user_id, group_id, valid_from, valid_to |
| `role_bindings` | Role assignment at tenant/org/entity/site/resource scope | principal_type, principal_id, role_id, scope_type, scope_id |
| `service_accounts` | Non-human connector and automation identities | tenant_id, account_key, credential_ref, status |
| `audit_events` | Append-only security and business audit trail | tenant_id, actor, action, resource, occurred_at, correlation_id |
| `retention_policies` | Retention, legal hold and disposal policy | tenant_id, record_class, retention_period, legal_hold_rule |
| `legal_holds` | Scoped preservation holds | tenant_id, scope_type, scope_id, reason, effective_period |

### organisation

| Table | Purpose | Key logical attributes |
|---|---|---|
| `organisations` | Corporate group and organisational hierarchy | tenant_id, parent_id, organisation_type, name |
| `legal_entities` | Registered buyer/seller legal entities | tenant_id, organisation_id, registration_country, registration_no, functional_currency |
| `business_units` | Procurement, operations and business divisions | tenant_id, legal_entity_id, parent_id, code |
| `geographies` | Country, region, state/province, territory hierarchy | tenant_id, parent_id, geography_type, iso_code, timezone |
| `sites` | Plants, assembly, warehouses, R&D, service centres, offices, project sites | tenant_id, legal_entity_id, geography_id, site_type, timezone |
| `site_addresses` | Effective-dated site addresses | site_id, address_type, address_fields, valid_period |
| `site_relationships` | Operational, supplying, receiving and reporting links | from_site_id, to_site_id, relationship_type, valid_period |
| `site_calendars` | Working days, shifts and holiday calendars | site_id, calendar_id, valid_period |
| `cost_centres` | Financial responsibility dimensions | tenant_id, legal_entity_id, code, valid_period |
| `procurement_categories` | Hierarchical commodity/category taxonomy | tenant_id, parent_id, category_code, category_type |
| `organisation_site_assignments` | Business unit and organisation operating footprint | organisation_id, site_id, assignment_type, valid_period |

### supplier

| Table | Purpose | Key logical attributes |
|---|---|---|
| `suppliers` | Canonical global supplier identity; parent/ultimate parent | tenant_id, supplier_number, legal_name, parent_supplier_id, lifecycle_status |
| `supplier_legal_entities` | Registered supplier companies and tax identities | supplier_id, country_code, registration_id, tax_id_token, incorporation_date |
| `supplier_sites` | Manufacturing, service, sales, logistics, remittance and registered sites | supplier_legal_entity_id, site_code, site_type, geography_id |
| `supplier_addresses` | Effective-dated physical, postal and remittance addresses | supplier_site_id, address_type, valid_period |
| `supplier_contacts` | Named role-based supplier contacts | supplier_id, contact_role, contact_ref, communication_preference |
| `supplier_categories` | Configurable supplier classification values | tenant_id, category_code, category_family |
| `supplier_category_assignments` | Many-to-many supplier categorisation | supplier_id, category_id, valid_period, source |
| `supplier_capabilities` | Commodity, process, technology and service capabilities | supplier_id, capability_type, capability_code, evidence_id |
| `supplier_relationships` | Parent/subsidiary, JV, distributor, agent, subcontractor, related party | from_supplier_id, to_supplier_id, relationship_type, valid_period |
| `supplier_buyer_relationships` | Supplier relationship with buyer legal entity/business unit | supplier_id, buyer_legal_entity_id, business_unit_id, relationship_status |
| `supplier_site_approvals` | Site/category/commodity qualification and approval | supplier_site_id, buyer_scope_id, category_id, approval_status, valid_period |
| `supplier_certifications` | Quality, safety, environmental and industry certifications | supplier_id, supplier_site_id, certification_type, issuer, validity_period |
| `supplier_risk_profiles` | Dimensioned risk posture with source provenance | supplier_id, risk_domain, assessment_status, assessed_at |
| `supplier_status_history` | Append-only lifecycle and status transitions | supplier_id, from_status, to_status, reason, effective_at |
| `supplier_financial_profiles` | Payment terms, tax and finance profile references | supplier_legal_entity_id, currency, payment_terms_ref, verification_status |

### integration

| Table | Purpose | Key logical attributes |
|---|---|---|
| `source_systems` | Per-tenant connector instances, environments and regions | tenant_id, system_key, system_type, environment, region, connector_version |
| `source_objects` | Source feeds, entities, tables, endpoints and document libraries | source_system_id, object_type, object_key, schema_version |
| `source_records` | Immutable source identity/version/hash and payload pointer | source_system_id, source_object_id, source_record_key, source_version, payload_hash |
| `source_record_versions` | Observed revisions and source timestamps | source_record_id, source_version, source_updated_at, observed_at |
| `source_events` | Webhook/event inbox with idempotency | source_system_id, event_key, event_type, received_at, payload_ref |
| `sync_cursors` | Per-feed cursor/watermark state | source_system_id, feed_key, cursor, watermark |
| `ingestion_jobs` | Durable ingestion orchestration state | tenant_id, source_system_id, job_type, idempotency_key, status |
| `ingestion_attempts` | Retry and failure history | job_id, attempt_no, outcome, error_class, started_at |
| `dead_letter_items` | Quarantined unprocessable events/records | job_id, source_record_id, reason, resolution_status |
| `connector_credentials` | Vault references and credential lifecycle metadata | source_system_id, secret_ref, rotation_due_at, status |
| `connector_mappings` | Versioned source-to-canonical mapping profiles | source_system_id, source_object_id, mapping_version, status |
| `connector_health_checks` | Connectivity, latency, rate limit and health history | source_system_id, checked_at, health_status, metrics |
| `data_quality_issues` | Ingestion validation and reconciliation issues | source_record_id, rule_key, severity, status |

### mapping

| Table | Purpose | Key logical attributes |
|---|---|---|
| `canonical_identifiers` | Canonical identifier registry for all entity classes | tenant_id, entity_type, canonical_entity_id, identifier_type, value |
| `source_entity_links` | Source record to canonical entity resolution decisions | source_record_id, entity_type, canonical_entity_id, match_method, confidence, decision |
| `entity_match_candidates` | Candidate matches with explainable feature evidence | source_record_id, candidate_entity_id, score, feature_evidence |
| `record_relationship_links` | Cross-source relationships among operational records | from_source_record_id, to_source_record_id, relationship_type, confidence |
| `identity_merge_events` | Audited merge, split and re-parent decisions | entity_type, survivor_id, merged_id, decision_actor, effective_at |
| `reference_data_mappings` | Code-set mapping across source systems | source_system_id, source_code_set, source_value, canonical_value, valid_period |

### document

| Table | Purpose | Key logical attributes |
|---|---|---|
| `document_assets` | Logical document identity, immutable versions and storage references | tenant_id, logical_document_key, version_key, sha256, media_type, authority_status |
| `document_relations` | Supersedes, amends, incorporates, references and attachment relationships | from_document_id, to_document_id, relation_type, effective_period |
| `document_extraction_runs` | Parser/OCR/model version and execution lineage | document_version_id, run_no, parser_version, model_version, output_hash |
| `document_sections` | Page/section-level text with offsets and content hash | extraction_run_id, section_path, page_range, text_hash |
| `document_classifications` | Document type, language, sensitivity and confidence | document_version_id, classification, language, confidence |
| `extracted_facts` | Typed extracted values with evidence spans and review status | extraction_run_id, fact_type, value, confidence, evidence_span, review_status |
| `extracted_clauses` | Clause text, type, location, extraction confidence and authority review | document_version_id, clause_ref, clause_type, text, page_range, review_status |
| `document_access_policies` | Document-level access and handling constraints | document_id, classification, access_scope, retention_policy_id |
| `document_processing_issues` | Parsing, OCR, malware and extraction exceptions | document_version_id, issue_type, severity, status |

### contract

| Table | Purpose | Key logical attributes |
|---|---|---|
| `contracts` | Stable agreement identity and lifecycle | tenant_id, contract_number, contract_family, governing_buyer_entity_id, status |
| `contract_parties` | Buyer, supplier, guarantor, agent, subcontractor and other party roles | contract_id, party_type, party_id, role, valid_period |
| `contract_versions` | Immutable contract version snapshots and execution state | contract_id, version_no, document_version_id, signature_status, executed_at, valid_period |
| `contract_relationships` | Parent/child, framework/call-off, master/SOW, novation and replacement links | from_contract_id, to_contract_id, relationship_type |
| `contract_scopes` | Sites, legal entities, categories, programs, regions and operating scope | contract_version_id, scope_type, scope_id, inclusion_mode, valid_period |
| `contract_lines` | Commercial line identity for goods, services or hybrid deliverables | contract_version_id, line_no, line_type, item_or_service_ref, description |
| `contract_line_scopes` | Line-specific site, product, service, program and delivery scope | contract_line_id, scope_type, scope_id, valid_period |
| `contract_pricing_terms` | Fixed, unit, tiered, indexed, cost-plus, milestone and rate-card pricing | contract_line_id, pricing_method, currency, amount_or_formula, valid_period |
| `contract_price_components` | Surcharges, rebates, discounts, freight, duties, taxes and pass-throughs | pricing_term_id, component_type, basis, rate, cap_floor |
| `contract_delivery_terms` | Incoterms, delivery points, lead times, schedules and title/risk transfer | contract_version_id, incoterm, delivery_point, lead_time, valid_period |
| `contract_service_terms` | Service levels, availability, response/resolution, staffing and acceptance | contract_line_id, service_metric, target, measurement_window |
| `contract_quality_terms` | Specifications, tolerances, inspection, certification and defect obligations | contract_line_id, quality_requirement, acceptance_rule, severity |
| `contract_warranty_terms` | Duration, trigger, coverage, exclusions, remedy and cost responsibility | contract_line_id, warranty_type, duration, trigger, remedy |
| `contract_payment_terms` | Payment triggers, due dates, retainage, milestones and early-pay discounts | contract_version_id, trigger_type, net_days, retainage_rule |
| `contract_obligation_refs` | Links authoritative clauses/terms to canonical obligations | contract_version_id, clause_id, obligation_id, authority_status |
| `contract_amendments` | First-class amendment proposal, review, execution and lifecycle | contract_id, amendment_number, amendment_type, status, proposed_effective_date |
| `amendment_parties` | Signatories and approval parties for amendments | amendment_id, party_id, role, signature_status, signed_at |
| `amendment_changes` | Typed change set: add/replace/remove terms, scope, price or dates | amendment_id, target_type, target_id, operation, before_value, after_value |
| `amendment_approvals` | Commercial, legal, quality, finance and delegated authority approvals | amendment_id, approval_stage, approver_scope, decision, decided_at |
| `contract_events` | Append-only lifecycle events and status transitions | contract_id, event_type, actor, occurred_at, source_ref |
| `contract_obligations_snapshots` | Resolved contractual position at a point in time | contract_id, as_of_date, resolution_hash, included_versions |
| `contract_renewal_options` | Renewal, extension, notice and auto-renewal terms | contract_version_id, option_type, notice_period, exercise_window |
| `contract_disputes` | Disputed interpretation, authority or commercial terms | contract_id, amendment_id, dispute_type, status, resolution |

### commercial

| Table | Purpose | Key logical attributes |
|---|---|---|
| `goods_catalog_items` | Canonical goods/material/component identity | tenant_id, item_code, description, commodity_id, base_uom |
| `service_catalog_items` | Canonical service and service deliverable identity | tenant_id, service_code, service_family, unit_of_measure |
| `commodities` | Commodity, material and service taxonomy | tenant_id, parent_id, commodity_code, risk_class |
| `units_of_measure` | Canonical UOM registry | uom_code, dimension, precision |
| `uom_conversions` | Effective-dated UOM conversions | from_uom, to_uom, factor, valid_period |
| `product_programs` | Vehicle/platform/program and lifecycle references | tenant_id, program_code, vehicle_platform, lifecycle_stage |
| `part_supplier_qualifications` | Approved supplier-site-part/program combinations | supplier_site_id, item_id, program_id, qualification_status, valid_period |
| `commercial_schedules` | Volume, delivery, call-off, capacity and milestone schedules | contract_line_id, schedule_type, quantity_or_value, period |
| `indexation_rules` | Indexed pricing formulas and published index references | pricing_term_id, index_key, formula, reset_frequency |
| `rebate_programs` | Volume, performance and growth rebate programmes | contract_id, rebate_type, threshold, calculation_basis, period |

### procurement

| Table | Purpose | Key logical attributes |
|---|---|---|
| `purchase_requisitions` | Source-owned demand request identity and normalized snapshot | tenant_id, source_record_id, buyer_entity_id, requester_scope, status |
| `purchase_orders` | PO header normalized from source systems | tenant_id, source_record_id, buyer_entity_id, supplier_legal_entity_id, currency, status |
| `purchase_order_lines` | Goods, service and mixed PO lines | purchase_order_id, line_no, line_type, item_or_service_id, quantity, unit_price |
| `purchase_order_schedules` | Delivery/service period schedule and ship-to/service site | po_line_id, schedule_no, site_id, due_date, quantity |
| `purchase_order_change_orders` | PO revision and change-order history | purchase_order_id, revision, change_type, approval_status, effective_at |
| `goods_receipts` | Goods receipt headers and source lineage | purchase_order_id, receiving_site_id, receipt_no, received_at, status |
| `goods_receipt_lines` | Accepted, rejected, damaged and quarantined quantities | goods_receipt_id, po_line_id, quantity_received, quantity_accepted, quantity_rejected |
| `service_entries` | Service entry sheets / work performed records | purchase_order_id, service_site_id, service_period, submitted_by, status |
| `service_entry_lines` | Service quantities, milestones and deliverables claimed | service_entry_id, po_line_id, quantity, milestone_ref, acceptance_status |
| `delivery_events` | Shipment, ASN, carrier and delivery milestones | po_schedule_id, event_type, occurred_at, quantity, location |
| `returns_and_rejections` | Return-to-vendor and rejection transactions | receipt_line_id, quantity, reason, disposition, source_ref |

### quality

| Table | Purpose | Key logical attributes |
|---|---|---|
| `quality_profiles` | Supplier/site/product quality status and scope | supplier_site_id, item_id, program_id, status, valid_period |
| `inspection_plans` | Incoming, in-process, final and service inspection plans | tenant_id, plan_type, scope, revision |
| `inspections` | Inspection execution and source references | source_record_id, supplier_site_id, site_id, inspection_type, result |
| `inspection_measurements` | Measured values, limits, UOM and acceptance results | inspection_id, characteristic, measured_value, lower_limit, upper_limit |
| `nonconformance_reports` | NCR identity, classification, severity and disposition | inspection_id, item_id, defect_code, severity, status |
| `corrective_actions` | CAPA tasks, owners, due dates, verification and closure | ncr_id, action_type, owner_scope, due_at, status |
| `quality_certificates` | Certificates, scope, issuer, validity and revocation | supplier_site_id, certificate_type, issuer, valid_period, document_id |
| `warranty_claims` | Warranty claim lifecycle and entitlement references | supplier_id, contract_id, item_id, failure_date, claim_status |
| `replacement_requests` | Replacement authorisation and reason | warranty_claim_id, original_delivery_ref, quantity, approval_status |
| `replacement_receipts` | Replacement delivery and acceptance evidence | replacement_request_id, receipt_line_id, accepted_quantity |
| `replacement_commercial_links` | Links replacement flows to PO/invoice/credit to prevent duplicate charging | replacement_request_id, po_line_id, invoice_line_id, credit_line_id |

### maintenance

| Table | Purpose | Key logical attributes |
|---|---|---|
| `assets` | Equipment, tooling, facilities and maintainable asset identity | tenant_id, asset_tag, site_id, asset_class, criticality |
| `functional_locations` | Plant/line/cell hierarchy for asset location | tenant_id, parent_id, site_id, location_code |
| `maintenance_plans` | Preventive/predictive maintenance plan identity | asset_id, plan_type, frequency, valid_period |
| `maintenance_plan_tasks` | Required task/checklist and acceptance criteria | maintenance_plan_id, task_code, task_description, mandatory |
| `work_orders` | Maintenance work order normalized from EAM/CMMS | source_record_id, asset_id, site_id, work_type, status |
| `work_order_operations` | Labour, parts, service operations and planned effort | work_order_id, operation_no, operation_type, planned_quantity |
| `work_order_task_results` | Completed task evidence, readings, technician and timestamp | work_order_id, task_id, result, evidence_ref, performed_at |
| `maintenance_acceptances` | Technical verification and contractual acceptance decisions | work_order_id, acceptance_type, accepted_by, accepted_at, result |
| `downtime_events` | Asset/line downtime and production impact | asset_id, started_at, ended_at, downtime_reason, impact |

### finance

| Table | Purpose | Key logical attributes |
|---|---|---|
| `invoices` | Supplier invoice headers normalized from source systems | source_record_id, supplier_legal_entity_id, buyer_entity_id, invoice_no, currency, status |
| `invoice_lines` | Goods/services, quantities, rates, taxes, charges and references | invoice_id, po_line_id, line_type, quantity, unit_price, net_amount |
| `invoice_tax_lines` | Tax jurisdiction, tax type, rate and amount | invoice_line_id, jurisdiction, tax_code, rate, amount |
| `invoice_holds` | Source hold codes and SCC hold interpretation | invoice_id, hold_code, reason, status, source_ref |
| `credit_debit_notes` | Credit/debit note header and lifecycle | supplier_id, note_type, note_no, currency, issue_date, status |
| `credit_debit_note_lines` | Note lines linked to invoice/PO/entitlement | note_id, invoice_line_id, po_line_id, amount, reason |
| `credit_entitlements` | Contractual credit/rebate/recovery entitlement and due date | obligation_id, supplier_id, amount_basis, due_date, status |
| `credit_recovery_events` | Requested, issued, received, posted, accepted and applied events | entitlement_id, event_type, event_at, amount, source_ref |
| `credit_note_applications` | Application of credit notes against invoices or balances | note_line_id, invoice_id, applied_amount, applied_at |
| `payments` | Payment, remittance and settlement source records | invoice_id, payment_ref, paid_amount, currency, paid_at, status |
| `fx_rate_sets` | FX source, rate type, fixing date, publication and version | provider, rate_type, base_currency, quote_currency, fixing_date, rate |
| `fx_calculations` | Reproducible conversion inputs, formula, precision and rounding | evaluation_id, fx_rate_id, source_amount, converted_amount, rounding_policy |
| `financial_adjustments` | Disputed charges, recoveries, offsets and approved adjustments | case_id, adjustment_type, amount, currency, approval_status |
| `cost_allocations` | Allocation to entity, site, cost centre, program and ledger dimensions | financial_record_id, cost_centre_id, site_id, amount, currency |

### trade

| Table | Purpose | Key logical attributes |
|---|---|---|
| `trade_classifications` | HS/tariff codes and jurisdictional classification versions | code_system, code, jurisdiction, description, valid_period |
| `origin_determinations` | Country/region of origin, rules, supporting evidence and status | item_id, supplier_site_id, origin_country, determination_method, valid_period |
| `customs_valuations` | Customs value basis, adjustments, currency and supporting calculation | shipment_ref, valuation_basis, declared_value, currency |
| `tariff_measures` | Duty/tariff measure, rate, trade remedy and effective period | jurisdiction, classification_id, origin_country, destination_country, rate |
| `trade_entries` | Import/export entry and declaration source records | source_record_id, importer_entity_id, entry_no, jurisdiction, status |
| `trade_cost_components` | Tariff, duty, brokerage, freight and surcharge components | trade_entry_id, component_type, basis, rate, amount |
| `trade_rule_sources` | Official source, publication, version and effective date provenance | source_name, jurisdiction, version, published_at, valid_period |
| `trade_assessments` | Contractual tariff pass-through and customs charge assessment | invoice_line_id, tariff_measure_id, expected_amount, charged_amount, result |

### risk

| Table | Purpose | Key logical attributes |
|---|---|---|
| `screening_sources` | Sanctions/watchlist/adverse-media source registry and version | provider, list_type, jurisdiction, version, published_at |
| `screening_subjects` | Supplier, legal entity, director or beneficial-owner screening subject | subject_type, subject_id, identifiers, jurisdiction |
| `screening_runs` | Screening execution, source versions and coverage | subject_id, screening_source_id, run_at, status |
| `screening_matches` | Potential matches with name/identifier/alias match evidence | screening_run_id, matched_record_ref, match_score, match_basis |
| `screening_reviews` | Human disposition, rationale, reviewer and escalation | screening_match_id, disposition, rationale, reviewer_id, decided_at |
| `beneficial_ownership_links` | Lawfully sourced ownership/control relationships | subject_id, owner_subject_id, ownership_pct, source_ref, valid_period |
| `risk_assessments` | Dimensioned supplier/site/country/commodity/program risk results | subject_type, subject_id, risk_domain, assessment_version, result |
| `risk_indicators` | Explainable signals and supporting source/evidence references | risk_assessment_id, indicator_type, severity, evidence_ref |
| `risk_exposures` | Contracts, POs, invoices, sites and spend exposed to a risk event | risk_indicator_id, exposure_type, exposure_id, amount, currency |

### obligation

| Table | Purpose | Key logical attributes |
|---|---|---|
| `obligation_types` | Configurable taxonomy of contractual obligation types | tenant_id, obligation_code, family, applies_to |
| `obligations` | Canonical obligation identity across contract versions | tenant_id, obligation_key, obligation_type_id, title, owner_domain |
| `obligation_versions` | Versioned obligation meaning, rule inputs and validity | obligation_id, version_no, source_clause_ref, valid_period, authority_status |
| `obligation_scopes` | Entity/site/supplier/item/program/transaction scope | obligation_version_id, scope_type, scope_id, inclusion_mode |
| `obligation_triggers` | Event/time/threshold triggers and evaluation windows | obligation_version_id, trigger_type, trigger_expression, window |
| `obligation_deadlines` | Notice, delivery, response, payment, credit and cure deadlines | obligation_version_id, deadline_type, offset, calendar_id |
| `obligation_evidence_requirements` | Required evidence types, freshness, authority and completeness | obligation_version_id, evidence_type, required, acceptance_rule |
| `obligation_dependencies` | Prerequisite, exception, override and precedence relationships | obligation_id, dependent_obligation_id, dependency_type |
| `obligation_source_links` | Traceable links to clause, amendment, document and source record | obligation_version_id, source_type, source_id, source_location |
| `obligation_applicability_instances` | Resolved obligation instances for PO/receipt/invoice/work/service period | obligation_version_id, target_type, target_id, applicable_period |
| `obligation_resolutions` | Human/legal decision on ambiguous authority or interpretation | obligation_version_id, decision, rationale, approver_scope, decided_at |

### evidence

| Table | Purpose | Key logical attributes |
|---|---|---|
| `evidence_items` | Canonical evidence item identity and provenance | tenant_id, evidence_type, source_record_id, document_version_id, hash |
| `evidence_versions` | Immutable observed versions and validity/freshness | evidence_item_id, version_no, observed_at, valid_period, hash |
| `evidence_links` | Typed relationship to obligations, findings, cases and transactions | evidence_version_id, target_type, target_id, relationship_type |
| `evidence_requirements` | Evaluation-time requirement instance and status | obligation_instance_id, evidence_type, required_by, status |
| `evidence_assessments` | Authenticity, completeness, relevance and freshness assessments | evidence_version_id, assessment_type, result, confidence, reviewer |
| `evidence_conflicts` | Conflicting evidence and resolution workflow | evidence_item_a_id, evidence_item_b_id, conflict_type, status |
| `evidence_provenance_events` | Append-only acquisition, transformation and review lineage | evidence_version_id, event_type, actor, occurred_at, details_hash |

### assurance

| Table | Purpose | Key logical attributes |
|---|---|---|
| `evaluation_runs` | Deterministic rule evaluation run with reproducible inputs | tenant_id, rule_version_id, as_of_time, input_snapshot_hash, status |
| `evaluation_targets` | Transaction/contract/supplier/site target evaluated | evaluation_run_id, target_type, target_id |
| `evaluation_results` | Outcome, expected/observed values, tolerance and explanation | evaluation_target_id, obligation_instance_id, result, expected, observed |
| `findings` | Actionable discrepancy or compliance finding | tenant_id, finding_key, finding_type, severity, status, first_detected_at |
| `finding_evidence_links` | Evidence and calculation lineage supporting a finding | finding_id, evidence_version_id, support_type |
| `assurance_cases` | Long-running supplier assurance investigation/case | tenant_id, case_number, supplier_id, case_type, priority, status |
| `case_findings` | Findings grouped into an investigation | case_id, finding_id, relationship_type |
| `case_events` | Append-only case lifecycle and SLA events | case_id, event_type, actor, occurred_at, payload_hash |
| `case_tasks` | Human/automated investigation tasks and due dates | case_id, task_type, assignee_scope, due_at, status |
| `case_approvals` | Approval requests, delegation, decisions and evidence | case_id, approval_type, approver_scope, decision, decided_at |
| `corrective_action_plans` | Supplier corrective action plans, milestones and verification | case_id, supplier_id, plan_type, due_at, status |
| `corrective_action_items` | Individual action, owner, due date, evidence and closure | plan_id, action_description, owner, due_at, status |
| `supplier_responses` | Supplier response, clarification and dispute submissions | case_id, message_ref, response_type, received_at |
| `financial_recovery_actions` | Credit, debit, withholding, reimbursement and claim actions | case_id, entitlement_id, action_type, amount, status |
| `case_sla_policies` | Configurable response/resolution clocks and escalation rules | tenant_id, case_type, severity, response_target, resolution_target |
| `case_sla_events` | Clock start, pause, resume, breach and escalation history | case_id, sla_type, event_type, occurred_at |

### communication

| Table | Purpose | Key logical attributes |
|---|---|---|
| `communication_channels` | Email, portal, EDI and other channel configuration | tenant_id, channel_type, connector_id, status |
| `communication_threads` | Supplier conversation identity and participant scope | tenant_id, supplier_id, external_thread_key, channel_type |
| `communication_messages` | Inbound/outbound messages with immutable source references | thread_id, direction, message_key, sent_received_at, body_ref |
| `message_attachments` | Attachment links to document assets and evidence | message_id, document_version_id, attachment_role |
| `communication_templates` | Versioned notices, requests, reminders and escalations | tenant_id, template_key, version, locale, approval_status |
| `communication_delivery_events` | Sent, delivered, bounced, read and acknowledgement events | message_id, event_type, occurred_at, provider_ref |
| `communication_consents` | Supplier contact preferences and permitted communication purposes | supplier_contact_id, channel, purpose, status, valid_period |

### monitoring

| Table | Purpose | Key logical attributes |
|---|---|---|
| `monitoring_subscriptions` | What contracts, suppliers, obligations and feeds are monitored | tenant_id, subject_type, subject_id, monitoring_profile_id, status |
| `monitoring_profiles` | Versioned event, schedule and threshold monitoring profile | tenant_id, profile_key, version, trigger_definition |
| `monitoring_events` | Normalized change events from source systems and external feeds | tenant_id, event_type, subject_type, subject_id, occurred_at |
| `impact_assessments` | Affected obligations/contracts/sites/transactions from a change | monitoring_event_id, impact_type, impacted_object, severity |
| `monitoring_alerts` | Actionable alert, ownership, acknowledgement and closure | monitoring_event_id, alert_type, severity, status |
| `renewal_notice_calendars` | Renewal, expiry, notice and option windows | contract_id, notice_due_at, renewal_date, owner_scope |
| `obligation_deadline_instances` | Operational deadline clocks instantiated from obligations | obligation_instance_id, due_at, status, calendar_id |

### configuration

| Table | Purpose | Key logical attributes |
|---|---|---|
| `configuration_sets` | Tenant/site/business-unit configurable policy bundles | tenant_id, config_key, scope_type, scope_id, version |
| `rule_definitions` | Deterministic rule metadata and expression reference | tenant_id, rule_key, rule_family, expression_ref, version |
| `rule_versions` | Immutable executable rule versions and test fixtures | rule_id, version, effective_period, artifact_hash |
| `tolerance_profiles` | Currency, quantity, percentage, time and quality tolerances | tenant_id, profile_key, dimension, tolerance_value, currency |
| `kpi_definitions` | Metric formulas, dimensions, grain and ownership | tenant_id, kpi_key, formula_ref, grain, version |
| `workflow_definitions` | Case, approval, recovery and escalation workflow definitions | tenant_id, workflow_key, version, definition_ref |
| `approval_matrices` | Delegation of authority by value, risk, entity and category | tenant_id, matrix_key, scope, threshold, approver_role |
| `configuration_approvals` | Approval and publication lifecycle for config/rules | config_type, config_id, decision, approver, decided_at |
| `scenario_definitions` | Golden scenarios and expected outcomes for validation | tenant_id, scenario_key, version, expected_result |
| `scenario_runs` | Reproducible test execution against synthetic/controlled data | scenario_id, run_at, input_snapshot_hash, outcome |

### analytics

| Table | Purpose | Key logical attributes |
|---|---|---|
| `metric_snapshots` | Governed periodic KPI aggregates with lineage | tenant_id, metric_key, grain_key, period, value, source_watermark |
| `spend_facts` | Supplier/contract/category/site/currency spend facts | tenant_id, supplier_id, contract_id, site_id, period, amount |
| `supplier_scorecards` | Explainable scorecard results and metric contributions | supplier_id, scorecard_version, period, score, dimension_results |
| `report_definitions` | Governed report metadata, filters, access and version | tenant_id, report_key, version, definition_ref |
| `report_runs` | Report execution, data watermark and export lineage | report_id, requested_by, as_of_time, status, artifact_ref |
| `data_lineage_edges` | Lineage between source facts, canonical objects, metrics and outputs | from_object, to_object, lineage_type, transformation_version |

## 5. Relationship catalogue

These are principal logical relationships. Cardinality is generally one-to-many or many-to-many as indicated by junction entities. They are not a substitute for physical FK definitions.

| From | To | Key | Meaning |
|---|---|---|---|
| `organisation.organisations` | `organisation.organisations` | `parent_id` | Self hierarchy; tenant-scoped |
| `organisation.organisations` | `organisation.legal_entities` | `organisation_id` | One organisation may own many legal entities |
| `organisation.legal_entities` | `organisation.business_units` | `legal_entity_id` | One legal entity has many business units |
| `organisation.geographies` | `organisation.sites` | `geography_id` | Sites are located in a geography hierarchy |
| `organisation.legal_entities` | `organisation.sites` | `legal_entity_id` | Operating/legal ownership; site may need shared operating assignments |
| `supplier.suppliers` | `supplier.supplier_legal_entities` | `supplier_id` | One supplier group has multiple registered legal entities |
| `supplier.supplier_legal_entities` | `supplier.supplier_sites` | `supplier_legal_entity_id` | Legal entity operates multiple supplier sites |
| `supplier.suppliers` | `supplier.supplier_category_assignments` | `supplier_id` | Many-to-many supplier classification |
| `supplier.suppliers` | `supplier.supplier_buyer_relationships` | `supplier_id` | Supplier can serve multiple buyer entities |
| `supplier.supplier_sites` | `supplier.supplier_site_approvals` | `supplier_site_id` | Approval scoped to buyer/category/site |
| `integration.source_systems` | `integration.source_records` | `source_system_id` | Source record lineage |
| `integration.source_records` | `mapping.source_entity_links` | `source_record_id` | Source-to-canonical identity resolution |
| `mapping.canonical_identifiers` | `supplier.suppliers` | `canonical_entity_id` | Canonical supplier identifiers; typed entity reference |
| `contract.contracts` | `contract.contract_versions` | `contract_id` | One stable contract has immutable versions |
| `contract.contracts` | `contract.contract_parties` | `contract_id` | Many parties and roles per agreement |
| `contract.contract_versions` | `contract.contract_scopes` | `contract_version_id` | Version-specific scope |
| `contract.contract_versions` | `contract.contract_lines` | `contract_version_id` | Goods, services and hybrid lines |
| `contract.contract_lines` | `contract.contract_pricing_terms` | `contract_line_id` | Multiple pricing terms over effective periods |
| `contract.contracts` | `contract.contract_amendments` | `contract_id` | Zero or many amendments; no fixed cap |
| `contract.contract_amendments` | `contract.amendment_changes` | `amendment_id` | Typed, auditable change set |
| `contract.contract_amendments` | `contract.amendment_approvals` | `amendment_id` | Authority and approvals |
| `contract.contract_versions` | `contract.contract_obligations_snapshots` | `contract_id` | Resolved enforceable position as of date |
| `procurement.purchase_orders` | `procurement.purchase_order_lines` | `purchase_order_id` | PO lines may reference contract lines |
| `procurement.purchase_order_lines` | `procurement.goods_receipt_lines` | `po_line_id` | Goods fulfilment evidence |
| `procurement.purchase_order_lines` | `procurement.service_entry_lines` | `po_line_id` | Service fulfilment evidence |
| `finance.invoices` | `finance.invoice_lines` | `invoice_id` | Invoice line-level evaluation |
| `finance.invoice_lines` | `finance.credit_debit_note_lines` | `invoice_line_id` | Credit/debit traceability |
| `obligation.obligations` | `obligation.obligation_versions` | `obligation_id` | Stable obligation identity, versioned meaning |
| `obligation.obligation_versions` | `obligation.obligation_scopes` | `obligation_version_id` | Applicability scope |
| `obligation.obligation_versions` | `obligation.obligation_evidence_requirements` | `obligation_version_id` | Evidence requirements |
| `obligation.obligation_versions` | `obligation.obligation_applicability_instances` | `obligation_version_id` | Instantiate against transactions/service periods |
| `evidence.evidence_items` | `evidence.evidence_versions` | `evidence_item_id` | Immutable evidence versions |
| `evidence.evidence_versions` | `evidence.evidence_assessments` | `evidence_version_id` | Authenticity/completeness/relevance review |
| `assurance.evaluation_runs` | `assurance.evaluation_targets` | `evaluation_run_id` | One run evaluates many targets |
| `assurance.evaluation_targets` | `assurance.evaluation_results` | `evaluation_target_id` | Reproducible target outcomes |
| `assurance.findings` | `assurance.assurance_cases` | `case_findings` | Many findings can be investigated in a case |
| `assurance.assurance_cases` | `assurance.case_events` | `case_id` | Append-only lifecycle |
| `assurance.assurance_cases` | `assurance.corrective_action_plans` | `case_id` | Corrective action and verification |
| `monitoring.monitoring_events` | `monitoring.impact_assessments` | `monitoring_event_id` | Change impact fan-out |
| `risk.screening_runs` | `risk.screening_matches` | `screening_run_id` | Potential match records; human disposition required |
| `trade.trade_assessments` | `finance.invoice_lines` | `invoice_line_id` | Tariff/charge assessment against invoiced line |
| `maintenance.work_orders` | `maintenance.work_order_task_results` | `work_order_id` | Task-level service completion evidence |
| `quality.warranty_claims` | `quality.replacement_requests` | `warranty_claim_id` | Warranty replacement lifecycle |

## 6. Goods, services and hybrid modelling

`contract.contract_lines.line_type` classifies a commercial line as `goods`, `service`, `hybrid_deliverable`, `milestone`, `subscription`, `capacity` or another tenant-configured type. Goods lines reference canonical items/commodities and support quantity/UOM, delivery schedules, GRN/inspection/acceptance. Service lines reference service catalogue items and support service periods, milestones, staffing, service levels, deliverables, service entries and acceptance. Hybrid contracts contain multiple line types and may link a goods line to installation, commissioning, maintenance or training service lines. Avoid a single nullable `item_id` as the only way to represent services.

## 7. Contract authority and amendment resolution

A contract has a stable identity and immutable versions. Amendments are separate records with typed changes, parties/signatories, approval stages, source documents and execution evidence. Resolution of the enforceable position at time T must consider: executed status; valid signatory/approval authority; effective period; scope; precedence clauses; supersession; disputes; and amendment-specific partial changes. Draft/unsigned amendments remain visible but do not alter the binding position unless tenant policy and legal review explicitly establish otherwise. Store a reproducible resolved snapshot/hash for each evaluation.

## 8. Global temporal, currency and localisation rules

- Store instants as UTC `timestamptz`; retain source timezone and local business date where needed. Use IANA timezone identifiers and site-specific business calendars.
- Use ISO 3166 country codes, ISO 4217 currency codes and controlled UOM codes. Do not hard-code USD as the only currency; store transaction, contract, functional and reporting currencies distinctly.
- FX records require provider/source, rate type, fixing date/time, publication/version, base/quote currency, rate precision and valid period. FX calculations retain formula, inputs and rounding policy.
- Effective-dated records use explicit `valid_from`/`valid_to` semantics; define whether intervals are half-open `[from,to)` and apply consistently.
- Preserve original language, detected language, translation provider/version and original text. Translation must never replace the source document.

## 9. Source integration and data ownership

ApexERP, ApexDMS, ApexQMS and ApexMail are synthetic source systems for scenario generation. Each is a separate connector instance in the integration model. A real customer may connect multiple instances of SAP, Oracle, Dynamics, Coupa/Ariba, CLM, QMS, EAM/CMMS, SharePoint, Outlook or custom APIs. SCC does not directly query source databases; integrations use approved APIs, events, webhooks, managed file exchange or customer-approved connectors. Source operational records are not recreated as SCC-owned editable records.

Recommended ownership: source provider owns PO/GRN/invoice/payment/inspection/work order/email/contract binary originals; SCC owns canonical mappings, extracted representations, resolved obligation model, evidence graph, evaluation results, findings, cases, approvals, monitoring state and analytics lineage. Source records remain immutable snapshots/references in SCC.

## 10. Tenant isolation, security and governance requirements

Before any physical implementation: composite tenant-aware PK/FK patterns for all tenant-owned relations; RLS ENABLE and FORCE; transaction-scoped tenant context; no application role bypass; least-privilege grants; separate migration owner/runtime role; encrypted secrets in a vault; document-level classification/access controls; audit events for reads of sensitive data where required; retention/legal hold; region-aware storage/processing; data-subject and deletion workflows consistent with legal holds; and explicit cross-tenant negative tests.

Critical tables should use append-only event/history records for source observations, amendment events, approvals, evidence provenance, evaluation runs, case events, screening reviews and financial recovery events. Correct errors by superseding/correcting with lineage, not destructive updates.

## 11. Scale and performance design

Design for 10k+ suppliers, 30k+ contracts, many amendments, high-volume PO/receipt/invoice lines and event streams. Index tenant + business key, effective dates, supplier/site/contract IDs, source system + source key, event timestamps and case status. Partitioning by tenant/region/time is a measured physical-design decision. Use asynchronous ingestion, idempotency keys, backpressure, retries, dead-letter handling, replay, watermarks and per-connector rate limits. Avoid premature sharding; benchmark representative workloads before selecting partition strategy.

## 12. Scenario coverage

| ID | Scenario | Required model coverage | Expected assurance behaviour | Priority |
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

## 13. Open design decisions before schema sign-off

1. **Tenant topology:** shared multi-tenant database with strict RLS vs regional database-per-tenant / hybrid isolation tiers. Decide using customer security and residency requirements.
2. **Canonical supplier identity:** define deduplication keys and trusted identifiers by jurisdiction; avoid treating tax IDs as globally unique or universally available.
3. **Contract party model:** confirm support for consortiums, subcontractor flow-downs, distributors, agents, guarantors and multi-party signatures.
4. **Contract line abstraction:** validate line types for goods, recurring services, milestone services, subscriptions, capacity, construction and bundled deliverables.
5. **Authority resolution:** legal precedence rules and how partial amendment changes are consolidated require legal/commercial policy ownership.
6. **Trade data licensing:** identify authoritative tariff, sanctions and FX data providers, licensing constraints, update cadence and retention rights.
7. **Privacy:** beneficial ownership and personal contact data need jurisdiction-specific lawful basis, minimisation, access and retention controls.
8. **Evidence storage:** select customer-approved object storage, region, encryption/key ownership, malware scanning and retention controls.
9. **External model use:** decide permitted model providers, regional processing, zero-retention terms, redaction and human-review thresholds.
10. **Analytics grain:** approve spend/operational fact grains and definitions to prevent double-counting across PO, receipt, invoice, credit and payment lifecycle.
11. **Event semantics:** define source event ordering, late-arriving data, replay, deletion/tombstone and reconciliation contracts.
12. **Reference data governance:** define ownership and approval for commodity, UOM, geography, currency, tax, Incoterms and supplier category taxonomies.

## 14. Recommended design sign-off sequence

1. Approve business capability map and domain boundaries.
2. Review supplier and global organisation model with representative multi-country/site examples.
3. Review contract party/scope/line/amendment/authority model using goods, services and hybrid examples.
4. Validate every scenario in Section 12 end-to-end, including source-to-evidence lineage.
5. Resolve open decisions in Section 13 and record owners.
6. Approve canonical entity definitions, identifiers, cardinalities and temporal semantics.
7. Produce physical PostgreSQL model and migration plan from the signed logical model; only then run schema validation in a disposable environment.
8. Separately authorize implementation, test data generation and later controlled integration. Live ingestion remains disabled until explicit authorization.

## 15. Explicit non-goals at this stage

This v4 is not an executable migration, not a claim of PostgreSQL validation, not a production security certification, not a vendor-specific integration contract, and not approval to start coding or ingest live customer data.
