"""Rich, reusable enterprise content blocks with compatible wording alternatives (R10, R13, R14).

Every block uses named placeholders bound from validated business facts. No block invents
unauthorized commercial obligations (payment terms, liability caps, penalties, or governing law),
and no block contains internal labels such as 'mock', 'synthetic', 'dummy', or 'fake'.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.doc_maker.models import DocumentMakerError
from app.doc_maker.rules import deterministic_pick_index


@dataclass(frozen=True)
class ContentBlock:
    block_id: str
    paragraphs_options: tuple[tuple[str, ...], ...]  # Each option is a tuple of full paragraphs


CONTENT_BLOCKS: dict[str, ContentBlock] = {
    # ------------------------------------------------------------------
    # G01: Master Supply Agreement
    # ------------------------------------------------------------------
    "g01_scope_purpose": ContentBlock(
        "g01_scope_purpose",
        (
            (
                "This Master Supply Agreement ('Agreement') establishes the commercial, operational, and governance framework under which {supplier_name} ('Supplier') shall manufacture, inspect, package, and deliver the approved production components identified in the attached Goods Schedule to {buyer_name} ('Buyer') at the designated manufacturing site(s) ({site_list}).",
                "Each covered product is defined by its controlled part identifier, drawing or specification revision, unit of measure, and approved receiving facility. Unless expressly added through a written schedule revision signed by authorized representatives of both parties, this Agreement applies exclusively to the cataloged product-revision-site combinations referenced herein.",
            ),
            (
                "{buyer_name} ('Buyer') and {supplier_name} ('Supplier') enter into this Master Supply Agreement to govern the recurring procurement and supply of the production components listed in the Goods Schedule for delivery to {site_list}.",
                "The scope of supply is strictly bounded by each item's controlled identifier, current revision, unit of measure, and receiving plant. No unlisted part, alternate material revision, or unapproved manufacturing facility is authorized under this Agreement absent formal written amendment.",
            ),
        ),
    ),
    "g01_term_and_renewal": ContentBlock(
        "g01_term_and_renewal",
        (
            (
                "This Agreement takes effect on {effective_from_display} and, unless earlier modified or terminated in accordance with its written governance provisions, remains in force until {effective_to_display}. Operational obligations, accepted warranty commitments, unresolved quality remedies, and accrued rebate or credit settlements expressly designated as surviving expiration shall remain enforceable until fully discharged.",
                "Any extension beyond the stated term requires a written renewal instrument referencing this Agreement identifier ({document_id}), its current revision ({document_version}), and the revised effective window. Silent continuation of deliveries does not create an automatic multi-year renewal.",
            ),
            (
                "The initial effective period of this Agreement runs from {effective_from_display} through {effective_to_display}. Provisions relating to open purchase orders issued prior to expiration, active nonconformance remedies, record retention, and surviving commercial adjustments remain in effect until properly closed.",
                "Neither party is obligated to renew this Agreement. Renewals take effect solely upon execution of a dated extension document confirming applicable schedules, pricing windows, and authorized signatories.",
            ),
        ),
    ),
    "g01_definitions_summary": ContentBlock(
        "g01_definitions_summary",
        (
            (
                "For clarity of administration across the contract pack, 'Purchase Order' means a written procurement authorization issued by Buyer citing this Agreement and specifying product identifier, revision, quantity, delivery facility, and requested date; 'Accepted Quantity' means units formally released to unrestricted stock following incoming quality disposition; and 'Applicable Schedule' means the active, approved pricing, quality, or commercial annex incorporated under this Agreement.",
                "References to days denote calendar days unless business days are expressly stated. All monetary schedules under this Agreement are expressed in {currency}, exclusive of statutory indirect taxes unless specifically noted otherwise.",
            ),
        ),
    ),
    "g01_po_formation": ContentBlock(
        "g01_po_formation",
        (
            (
                "Buyer initiates individual supply commitments solely by issuing written Purchase Orders or approved release schedules against this Agreement. Forecasts, planning estimates, and preliminary scheduling discussions are provided for capacity planning only and do not constitute binding purchase commitments.",
                "Each Purchase Order shall reference the applicable product identifier, revision, unit of measure, receiving plant, requested delivery date, and governing price schedule ({price_schedule_ref}). Supplier shall acknowledge receipt promptly and notify Buyer in writing of any scheduling constraint prior to dispatch.",
            ),
            (
                "No delivery commitment arises until Buyer issues an authorized Purchase Order referencing this Agreement ({document_id}). Supplier shall fulfill orders strictly against the stated revision, quantity, and receiving location, quoting the corresponding Purchase Order identifier on packing lists, advance shipping notices, certificates, and invoices.",
                "Non-binding forecasts shared for material planning do not obligate Buyer to place orders unless separately converted into a firm Purchase Order under an authorized release process.",
            ),
        ),
    ),
    "g01_document_hierarchy": ContentBlock(
        "g01_document_hierarchy",
        (
            (
                "This Agreement operates together with the approved subordinate instruments expressly incorporated by reference, including the applicable Product and Pricing Schedule ({price_schedule_ref}), the Supplier Quality Assurance Agreement ({qaa_ref}), and any separately executed commercial annexes or scoped written amendments ({rebate_ref_clause}).",
                "In the event of a specific, direct conflict between provisions covering the same subject and scope, the following precedence principles govern: (a) a duly approved, scope-specific written amendment overrides only the explicitly identified row or provision for transactions on or after its effective event; (b) a commercial schedule or quality agreement governs its dedicated technical or pricing subject matter over general wording in this Agreement; and (c) unamended provisions of all parent documents remain unchanged and in full force.",
            ),
        ),
    ),
    "g01_delivery_packaging": ContentBlock(
        "g01_delivery_packaging",
        (
            (
                "Supplier shall deliver covered goods to the receiving dock of the designated facility ({site_list}) in protective packaging suitable for manufacturing storage and handling, clearly labeled with Buyer's part identifier, specification revision, lot or batch number, Purchase Order reference, and net/gross quantity.",
                "Each shipment must be accompanied by a packing list and any controlled batch documentation mandated by the incorporated Supplier Quality Assurance Agreement. Shipments lacking required traceability documentation may be placed on receiving hold pending resolution.",
            ),
        ),
    ),
    "g01_receiving_and_acceptance": ContentBlock(
        "g01_receiving_and_acceptance",
        (
            (
                "Physical receipt at Buyer's loading dock confirms custody and quantity arrival only; it does not constitute technical acceptance or billing approval. Incoming goods remain subject to inspection, verification against controlled drawings and batch certificates, and formal quality disposition recorded by Buyer's quality team.",
                "Buyer records inspection outcomes separately as accepted, rejected, or held pending further evaluation. Billing entitlement, replacement remedies, and nonconformance workflows follow the disposition status established under the incorporated Quality Assurance Agreement.",
            ),
            (
                "Title to conforming deliveries transfers upon Buyer's formal acceptance disposition unless an authorized logistics annex specifies otherwise. Unresolved inspection holds are tracked distinctly from rejections until final review is documented.",
                "Supplier shall cooperate with incoming verification inquiries by supplying lot traceability records, inspection data, and certificate confirmations requested during receiving review.",
            ),
        ),
    ),
    "g01_pricing_incorporation": ContentBlock(
        "g01_pricing_incorporation",
        (
            (
                "Unit prices applicable to covered products are maintained exclusively in the approved Product and Pricing Schedule ({price_schedule_ref}). No unilateral price adjustment, surcharge, packaging fee, or expedited freight charge may be billed unless expressly reflected in an approved schedule revision or written order authorization.",
                "Where a Purchase Order references a governed product, the applicable unit rate is determined by the active approved pricing row matching the product identifier, part revision, receiving plant, currency ({currency}), unit of measure, and designated applicability basis event.",
            ),
        ),
    ),
    "g01_invoicing_and_currency": ContentBlock(
        "g01_invoicing_and_currency",
        (
            (
                "Supplier shall issue itemized invoices denominated in {currency}, citing the governing Purchase Order, receiving reference, product identifier, revision, quantity, unit of measure, and unit price. Each invoice line must correspond to an identifiable order and delivery record to support accurate reconciliation.",
                "Invoices presenting mismatched quantities, superseded prices, missing references, or unsupported charges are subject to hold pending formal resolution and written documentation. Monetary figures are calculated using exact decimal arithmetic and rounded consistently at the defined line or invoice settlement stage in {currency}.",
            ),
        ),
    ),
    "g01_quality_incorporation": ContentBlock(
        "g01_quality_incorporation",
        (
            (
                "All technical specifications, inspection plans, batch certificate obligations, deviation authorization procedures, and nonconformance remedies are governed in detail by the incorporated Supplier Quality Assurance Agreement ({qaa_ref}). Compliance with that agreement is a prerequisite for routine lot release and ongoing supply qualification.",
                "Supplier shall maintain a documented quality management process covering raw material traceability, in-process controls, final inspection prior to dispatch, and timely retention of lot records for audit verification.",
            ),
        ),
    ),
    "g01_nonconformance_and_remedies": ContentBlock(
        "g01_nonconformance_and_remedies",
        (
            (
                "When delivered units fail to meet controlled specification requirements, Buyer shall document the defect in a formal Nonconformance Report referencing the affected batch, quantity, and inspection finding. Supplier-attributable nonconformances follow the approved remedy path, notice deadlines, and cost responsibility rules stated in the Quality Assurance Agreement.",
                "No nonconforming product may be shipped under concession unless Buyer has issued a prior written Deviation Approval explicitly specifying the affected lot, quantity, technical limit, validity window, and billing status.",
            ),
        ),
    ),
    "g01_authorized_changes": ContentBlock(
        "g01_authorized_changes",
        (
            (
                "No change to specification revision, manufacturing process, sub-tier material source, commercial pricing, delivery site, or contractual clause is effective unless approved in writing through a formal Contract Amendment or authorized Engineering Change Notice executed by designated representatives of both parties.",
                "Historical contract versions and prior approved schedules remain permanently archived as source records. A scoped amendment modifies only the specifically identified row, product, or provision from its stated effective date and basis event forward, without rewriting earlier historical instruments.",
            ),
        ),
    ),
    "g01_notices_and_records": ContentBlock(
        "g01_notices_and_records",
        (
            (
                "Formal notices under this Agreement—including amendment requests, schedule updates, nonconformance notifications, and remedy acknowledgments—shall be transmitted in writing referencing the applicable Agreement identifier ({document_id}), supplier code, and subject record. Informal verbal communications do not modify binding terms.",
                "Both parties shall maintain complete, accurate, and retrievable commercial and quality records—including Purchase Orders, shipping documents, inspection dispositions, certificates, invoices, credits, and written approvals—in support of contract governance and periodic reconciliation.",
            ),
        ),
    ),
    # ------------------------------------------------------------------
    # G06: Supplier Quality Assurance Agreement
    # ------------------------------------------------------------------
    "g06_spec_control": ContentBlock(
        "g06_spec_control",
        (
            (
                "This Supplier Quality Assurance Agreement ({document_id}) supplements Master Supply Agreement {parent_contract_id} by defining mandatory technical, inspection, certification, nonconformance, and corrective-action procedures for the product-revision scopes listed in the Product Quality Schedule.",
                "Supplier shall manufacture solely to the controlled drawing and specification revision stated on the active Purchase Order. Any proposed change to materials, tooling, heat treatment, surface finish, test methods, or manufacturing location requires prior written notification and formal Buyer engineering approval before first affected shipment.",
            ),
        ),
    ),
    "g06_certificate_requirements": ContentBlock(
        "g06_certificate_requirements",
        (
            (
                "Supplier shall verify that required test records and batch-specific certificates accurately reflect the physical lot shipped, show actual measured results against approved lower and upper limits, and carry an identifiable issuing authority, issue date, and specification revision reference.",
                "Certificates must be transmitted electronically or enclosed with the shipment documentation prior to incoming release review. Missing, expired, illegible, or revision-mismatched certificates prevent routine lot acceptance until rectified.",
            ),
        ),
    ),
    "g06_incoming_inspection": ContentBlock(
        "g06_incoming_inspection",
        (
            (
                "Buyer conducts incoming quality inspection in accordance with the controlled inspection plan assigned to each covered product and revision. Inspection activities may include visual verification, dimensional checks, packaging integrity review, and documentation verification against batch certificates.",
                "Buyer's decision not to inspect 100% of every lot, or to rely on sampling plans, does not relieve Supplier of responsibility for delivering fully conforming product across the entire shipment.",
            ),
        ),
    ),
    "g06_disposition_categories": ContentBlock(
        "g06_disposition_categories",
        (
            (
                "Following inspection, Buyer records an explicit disposition for every received unit using mutually recognized categories: ACCEPTED (conforming and released to unrestricted use), REJECTED (nonconforming and ineligible for routine use or billing), or HELD (quarantined pending engineering review, missing documentation, or supplier clarification).",
                "Held quantities shall not be presumed accepted or rejected until a final signed disposition is recorded. Partial lot splits are documented at the line and batch level so cumulative quantities remain reconciled.",
            ),
        ),
    ),
    "g06_deviation_procedure": ContentBlock(
        "g06_deviation_procedure",
        (
            (
                "When a minor, temporary departure from specification is identified prior to shipment or during receiving review, Supplier may submit a written Supplier Deviation Request detailing the exact product, batch number, affected quantity, characteristic variance, root cause, containment action, and proposed validity window.",
                "A deviation request confers zero authority to ship or bill until Buyer records an explicit written decision signed by the authorized approver role. Approved deviations apply solely to the identified lot, quantity, and validity dates; units already counted within an accepted disposition shall not be counted separately as a second billable quantity.",
            ),
        ),
    ),
    "g06_ncr_notification": ContentBlock(
        "g06_ncr_notification",
        (
            (
                "Upon identifying a rejected lot or systemic defect, Buyer issues a formal Nonconformance Report (NCR) citing the inspection identifier, affected batch, rejected quantity, defect classification, and objective evidence. Supplier shall formally acknowledge receipt of the NCR in writing and confirm containment of any potentially affected inventory in transit or at Supplier's facility.",
                "Where supplier attribution is under technical review, the NCR records attribution status explicitly as pending until root-cause verification concludes. Remedy deadlines triggered by acknowledgment commence only once the specified acknowledgment event is documented.",
            ),
        ),
    ),
    "g06_replacement_workflow": ContentBlock(
        "g06_replacement_workflow",
        (
            (
                "Replacement deliveries must carry a distinct replacement delivery reference explicitly linking back to the originating NCR and original rejected receipt so the replacement quantity is never confused with a new Purchase Order fulfillment.",
                "Replacement units are subject to the same controlled specification, batch certification, and incoming inspection requirements as original deliveries. Only formally accepted replacement units satisfy the open replacement quantity.",
            ),
        ),
    ),
    "g06_cost_responsibility": ContentBlock(
        "g06_cost_responsibility",
        (
            (
                "Cost responsibility for approved replacement remedies follows the exact commercial allocation established for the confirmed nonconformity. Return authorization numbers, packing instructions, and freight documentation must reference the parent NCR so accounts payable and quality records remain aligned.",
                "Where an alternative disposition such as return-for-credit or authorized rework is agreed instead of replacement, that selection shall be documented in writing and linked to the same NCR to prevent duplicate remedy execution.",
            ),
        ),
    ),
    "g06_corrective_action_8d": ContentBlock(
        "g06_corrective_action_8d",
        (
            (
                "For significant, recurring, or safety-critical nonconformances, Buyer may require Supplier to submit a structured 8D Corrective Action Report covering problem definition, immediate containment, verified root cause, permanent corrective actions, preventive updates, and effectiveness verification dates.",
                "Corrective action records remain open until Buyer's quality reviewer documents verification evidence and formally updates closure status.",
            ),
        ),
    ),
    "g06_record_retention": ContentBlock(
        "g06_record_retention",
        (
            (
                "Supplier shall retain production lot records, calibration certificates, material test reports, inspection results, deviation requests, NCR responses, and corrective-action closures in an organized, retrievable archive linked by part number, revision, and batch identifier for audit review upon reasonable notice.",
            ),
        ),
    ),
    # ------------------------------------------------------------------
    # C01: Product and Pricing Schedule
    # ------------------------------------------------------------------
    "c01_incorporation": ContentBlock(
        "c01_incorporation",
        (
            (
                "This Product and Pricing Schedule ({document_id}, Revision {document_version}) forms an integral commercial annex to Master Supply Agreement {parent_contract_id} between {buyer_name} and {supplier_name}. It establishes the approved net unit prices, applicable units of measure, currency, site scope, and validity windows for the cataloged products listed in the Pricing Schedule table below.",
                "This schedule reflects solely the approved pricing terms effective as of its issue date ({issued_on_display}). Subsequent amendments issued after this document's effective date are maintained as separate, versioned instruments and do not alter this archived historical schedule.",
            ),
        ),
    ),
    "c01_schedule_scope": ContentBlock(
        "c01_schedule_scope",
        (
            (
                "Each row in the Pricing Schedule carries a unique scope combining product identifier, controlled part revision, receiving plant, unit of measure, and half-open validity period (displayed through its inclusive final calendar day). Price rows are independent across product, revision, and site scopes unless expressly modified by a targeted amendment.",
            ),
        ),
    ),
    "c01_basis_event_context": ContentBlock(
        "c01_basis_event_context",
        (
            (
                "To avoid ambiguity when pricing changes across calendar boundaries, a single declared applicability event ({price_basis_display}) governs selection of the active rate row for every covered transaction. Only approved rows whose validity window contains the transaction's basis date are eligible.",
            ),
        ),
    ),
    "c01_currency_uom_rounding": ContentBlock(
        "c01_currency_uom_rounding",
        (
            (
                "All unit rates in this schedule are stated in {currency}, net of statutory indirect taxes and excluding separately authorized extras unless expressly listed. Exact decimal arithmetic shall be applied to every quantity-times-rate extension; rounding to two decimal places occurs consistently at the defined settlement precision.",
                "No unit-of-measure conversion factor may be assumed unless explicitly documented in an approved schedule annex. Transactions billed in an unapproved currency or mismatched unit of measure require formal review prior to approval.",
            ),
        ),
    ),
    "c01_version_control": ContentBlock(
        "c01_version_control",
        (
            (
                "Updates to this schedule shall be executed exclusively through numbered, approved written amendments identifying the exact target row reference, prior value, new value, effective date, and applicability event. Prior schedule versions remain preserved as immutable historical records for transaction date verification.",
            ),
        ),
    ),
    # ------------------------------------------------------------------
    # L01: Scoped Contract Amendment
    # ------------------------------------------------------------------
    "l01_background": ContentBlock(
        "l01_background",
        (
            (
                "This Contract Amendment ({document_id}, Revision {document_version}) modifies the explicitly identified pricing provision(s) in parent schedule {parent_contract_id}, previously executed between {buyer_name} and {supplier_name}. Its purpose is to record an authorized, scope-limited revision without replacing or rewriting the historical source instrument.",
            ),
        ),
    ),
    "l01_scoped_replacement": ContentBlock(
        "l01_scoped_replacement",
        (
            (
                "Only the specific schedule row(s) enumerated in the Amended Rows table below are superseded by this Amendment. All other products, revisions, receiving sites, units of measure, commercial rules, and prior valid periods remain governed by the unamended source schedule.",
            ),
        ),
    ),
    "l01_effective_event": ContentBlock(
        "l01_effective_event",
        (
            (
                "This Amendment takes effect on {effective_from_display} strictly with respect to covered transactions whose {applicability_event_display} falls on or after that date. Transactions whose governing basis event occurred prior to {effective_from_display} remain governed by the previously effective row unless an explicit retroactive adjustment is separately agreed in writing.",
                "Approval status is recorded explicitly in the authorization block. This Amendment has no legal or commercial effect over covered transactions until executed by authorized signatories of both parties.",
            ),
        ),
    ),
    "l01_unchanged_terms": ContentBlock(
        "l01_unchanged_terms",
        (
            (
                "Except for the targeted row replacement(s) documented in this Amendment, all remaining terms, definitions, quality obligations, rebate provisions, notice rules, and dispute procedures of the parent agreement and incorporated schedules remain unchanged and continue in full force and effect.",
            ),
        ),
    ),
    # ------------------------------------------------------------------
    # C03: Volume Rebate Agreement
    # ------------------------------------------------------------------
    "c03_eligibility_scope": ContentBlock(
        "c03_eligibility_scope",
        (
            (
                "This Volume Rebate Agreement ({document_id}) supplements Master Supply Agreement {parent_contract_id} by establishing a structured, single-method rebate arrangement between {buyer_name} and {supplier_name} for the designated measurement period ({rebate_period_display}).",
                "Qualifying spend comprises solely eligible net paid amounts allocated to covered product purchases within the measurement period, verified through matched invoice, payment, and credit application records. Ordered, unbilled, or unpaid invoice balances do not confer rebate qualification until paid and settled.",
            ),
        ),
    ),
    "c03_exclusions": ContentBlock(
        "c03_exclusions",
        (
            (
                "For clarity and consistent calculation, the following amounts are expressly excluded from qualifying spend: statutory indirect taxes, freight and handling charges, non-covered product lines, disputed unapproved charges, and the net value of returned, rejected, or credited purchases. Each qualifying return or credit reduces eligible spend exactly once so duplicate deductions or double counting are avoided.",
            ),
        ),
    ),
    "c03_threshold_mechanics": ContentBlock(
        "c03_threshold_mechanics",
        (
            (
                "The rebate calculation follows the single configured method ({rebate_method}) in {currency} as summarized in the Rebate Parameters table. Retrospective and incremental tier methods are mutually exclusive for the same spend population unless separately structured under disjoint schedules.",
            ),
        ),
    ),
    "c03_review_reconciliation": ContentBlock(
        "c03_review_reconciliation",
        (
            (
                "Following close of the measurement period, the parties shall compile a Rebate Calculation and Claim Statement listing each contributing invoice line, payment reference, excluded tax or freight amount, prior credit deduction, and resulting net eligible spend. Discrepancies in included invoices or payment dates shall be reconciled against source accounting records prior to issuing final approval.",
            ),
        ),
    ),
    "c03_settlement_discharge": ContentBlock(
        "c03_settlement_discharge",
        (
            (
                "Rebate settlement distinguishes explicitly between four lifecycle stages: (a) entitlement calculated under the agreement, (b) approved claim amount, (c) credit memo issued by Supplier, and (d) credit actually applied and posted against identified purchases. Issuing an unapplied memo alone does not discharge the settlement obligation until applied against Buyer's open balance.",
            ),
        ),
    ),
    "c03_survival_and_records": ContentBlock(
        "c03_survival_and_records",
        (
            (
                "Rebate measurement, reconciliation, and settlement obligations accrued during the covered measurement period expressly survive expiration of the parent supply agreement until fully reconciled and discharged. Both parties shall retain supporting payment, credit, and claim records for audit verification.",
            ),
        ),
    ),
    # ------------------------------------------------------------------
    # S01: Master Services Agreement
    # ------------------------------------------------------------------
    "s01_scope_purpose": ContentBlock(
        "s01_scope_purpose",
        (
            (
                "This Master Services Agreement ({document_id}) establishes the framework under which {supplier_name} ('Service Provider') performs authorized industrial maintenance, engineering, or technical support services for {buyer_name} ('Buyer') at the designated manufacturing site(s) ({site_list}).",
                "Specific technical deliverables, covered assets, shift staffing requirements, commercial rate cards, and service-level metrics are defined exclusively in executed Statements of Work (SOWs), Maintenance Contracts, Rate Cards, and Service Level Agreements incorporated under this Agreement.",
            ),
        ),
    ),
    "s01_definitions": ContentBlock(
        "s01_definitions",
        (
            (
                "'Statement of Work' means an authorized scope document executed under this Agreement describing tasks, site boundaries, staffing, and acceptance evidence. 'Work Date' means the actual calendar date on which authorized service labor was performed. 'Approved Time' means net productive minutes recorded and formally approved by Buyer's designated operational reviewer.",
            ),
        ),
    ),
    "s01_work_authorization": ContentBlock(
        "s01_work_authorization",
        (
            (
                "Service Provider shall commence billable work only upon receiving a valid written Work Order, Service Purchase Order, or executed SOW referencing this Agreement. Unapproved requests, informal verbal instructions, or out-of-scope tasks performed without prior written authorization are not billable.",
            ),
        ),
    ),
    "s01_sow_hierarchy": ContentBlock(
        "s01_sow_hierarchy",
        (
            (
                "Where subordinate instruments address overlapping subjects, a duly approved Rate Card governs authorized role/activity unit rates; an executed SOW governs specific deliverables, staffing shifts, and exclusions; an Availability SLA governs KPI measurement and calendars; and this Master Services Agreement governs overall framework administration.",
            ),
        ),
    ),
    "s01_service_acceptance": ContentBlock(
        "s01_service_acceptance",
        (
            (
                "Completion of physical maintenance activity does not by itself confer billing entitlement. Service Provider shall submit a Maintenance Service Report and required time/staffing evidence for review by Buyer's designated approver. Only work documented as formally accepted and approved proceeds to Service Entry Sheet posting and invoicing.",
            ),
        ),
    ),
    "s01_site_access_safety": ContentBlock(
        "s01_site_access_safety",
        (
            (
                "Personnel assigned to Buyer's manufacturing premises shall comply with all site safety protocols, lockout/tagout procedures, access badge controls, and qualification verification requirements. Buyer may restrict site access for any individual lacking required safety induction or role certification.",
            ),
        ),
    ),
    "s01_commercial_model": ContentBlock(
        "s01_commercial_model",
        (
            (
                "The commercial model applicable to each service line ({billing_model}) is governed exclusively by the corresponding SOW and Rate Card. Hourly labor engagements, fixed-fee scopes, and milestone deliverables are mutually exclusive per service line and shall not be blended during billing verification.",
            ),
        ),
    ),
    "s01_invoicing_evidence": ContentBlock(
        "s01_invoicing_evidence",
        (
            (
                "Invoices shall be issued in {currency} referencing the applicable Service Purchase Order, Service Entry Sheet, Work Order, covered role/activity code, approved quantity/hours, and effective rate. Spare parts, consumables, or reimbursable expenses require separate prior authorization and distinct invoice lines.",
            ),
        ),
    ),
    "s01_change_control": ContentBlock(
        "s01_change_control",
        (
            (
                "Changes to covered assets, authorized activities, shift staffing, role rates, overtime eligibility, or SLA targets require a formal written change order or amendment signed by authorized representatives of both parties prior to execution.",
            ),
        ),
    ),
    "s01_notices": ContentBlock(
        "s01_notices",
        (
            (
                "Operational notices, staffing substitution requests, work completion packages, and formal contract notifications shall be issued in writing referencing this Agreement ({document_id}) and the applicable subordinate Work Order or SOW identifier.",
            ),
        ),
    ),
    "s01_term_and_closure": ContentBlock(
        "s01_term_and_closure",
        (
            (
                "This Agreement remains effective from {effective_from_display} through {effective_to_display}. Open Work Orders initiated prior to expiration, pending SLA period reviews, unbilled approved service entries, and retained audit records continue through orderly closure.",
            ),
        ),
    ),
    # ------------------------------------------------------------------
    # S02: Statement of Work
    # ------------------------------------------------------------------
    "s02_objectives": ContentBlock(
        "s02_objectives",
        (
            (
                "This Statement of Work ({document_id}) defines the operational objectives, covered assets ({asset_list}), site boundaries ({site_list}), shift coverage, and acceptance deliverables performed by {supplier_name} under Master Services Agreement {parent_contract_id}.",
            ),
        ),
    ),
    "s02_included_excluded": ContentBlock(
        "s02_included_excluded",
        (
            (
                "Included activities encompass authorized preventive inspections, diagnostic troubleshooting, mechanical/electrical repair execution, restoration testing, and completion reporting for the listed assets. Excluded activities include capital equipment replacement, unauthorized structural modifications, and unapproved spare-parts supply unless separately authorized via written Purchase Order.",
            ),
        ),
    ),
    "s02_shift_coverage": ContentBlock(
        "s02_shift_coverage",
        (
            (
                "Staffing commitments are measured by distinct, qualified individuals fulfilling each scheduled shift—not merely aggregate worker-hours—so overlapping attendance by a single worker cannot satisfy two required positions simultaneously. Qualification records must remain valid throughout the assigned shift window.",
            ),
        ),
    ),
    "s02_substitutes_and_dependencies": ContentBlock(
        "s02_substitutes_and_dependencies",
        (
            (
                "When a planned technician is unavailable, Service Provider may deploy a qualified substitute only with prior written substitution authorization citing the planned worker, actual substitute, role code, qualification reference, and covered shift. Buyer shall provide reasonable asset access, safe isolation windows, and utility support required to perform scheduled tasks.",
            ),
        ),
    ),
    "s02_deliverables_acceptance": ContentBlock(
        "s02_deliverables_acceptance",
        (
            (
                "Every scheduled maintenance cycle or breakdown restoration requires a completed Maintenance Service Report, supporting technician timesheet approvals, and explicit operational sign-off confirming the asset returned to safe operating condition.",
            ),
        ),
    ),
    "s02_change_and_handover": ContentBlock(
        "s02_change_and_handover",
        (
            (
                "Changes to shift patterns, minimum headcount, covered assets, or qualification standards require a revised SOW approved in writing. Upon completion or transition of this SOW, Service Provider shall deliver updated maintenance logs, open ticket lists, and pending checklist records.",
            ),
        ),
    ),
    # ------------------------------------------------------------------
    # S05: Non-Comprehensive Maintenance Contract
    # ------------------------------------------------------------------
    "s05_scope": ContentBlock(
        "s05_scope",
        (
            (
                "This Non-Comprehensive Maintenance Contract ({document_id}) operates under Master Services Agreement {parent_contract_id} and governs time-and-materials maintenance labor performed on covered manufacturing asset(s) ({asset_list}) at {site_list}. Unlike a comprehensive flat-fee contract, labor is billed based on approved productive time, and replacement spares are handled separately.",
            ),
        ),
    ),
    "s05_labor_time_basis": ContentBlock(
        "s05_labor_time_basis",
        (
            (
                "Time entries must record actual start time, end time, unpaid break minutes, assigned role code, activity code, and associated Work Order identifier. Entries lacking supervisory approval, work acceptance, or valid Work Order linkage are excluded from billable totals.",
            ),
        ),
    ),
    "s05_approvals_evidence": ContentBlock(
        "s05_approvals_evidence",
        (
            (
                "Approved technician timesheets, authorized substitute rosters, and signed Maintenance Service Reports constitute the primary evidentiary basis for generating a Service Entry Sheet. Original attendance records and approvals must be retained intact even if a subsequent correction or late approval supplements the initial submission.",
            ),
        ),
    ),
    "s05_spares_separation": ContentBlock(
        "s05_spares_separation",
        (
            (
                "Spare parts, specialty consumables, OEM sub-assemblies, and third-party diagnostic charges are expressly excluded from hourly labor rates and shall not be automatically billed as part of a labor line. Each non-labor item requires separate prior authorization and distinct invoice documentation.",
            ),
        ),
    ),
    "s05_invoicing": ContentBlock(
        "s05_invoicing",
        (
            (
                "Service Provider shall invoice approved labor in {currency} referencing the corresponding Service Entry Sheet, Work Order, effective rate-card entry, and exact approved hours. Overtime premiums are excluded unless expressly approved in an authorized rate-card entry or signed amendment.",
            ),
        ),
    ),
    "s05_duration_changes": ContentBlock(
        "s05_duration_changes",
        (
            (
                "This maintenance contract remains active from {effective_from_display} through {effective_to_display}. Any addition of new equipment, alteration of labor eligibility rules, or revision of overtime authorization requires written amendment executed prior to the affected work date.",
            ),
        ),
    ),
    # ------------------------------------------------------------------
    # C02: Service Rate Card
    # ------------------------------------------------------------------
    "c02_engagement": ContentBlock(
        "c02_engagement",
        (
            (
                "This Service Rate Card ({document_id}, Revision {document_version}) defines the authorized hourly role and activity rates applicable to Maintenance Contract {parent_contract_id} between {buyer_name} and {supplier_name} in {currency}.",
            ),
        ),
    ),
    "c02_rate_basis": ContentBlock(
        "c02_rate_basis",
        (
            (
                "Applicable rates are resolved by matching the worker's authorized role code, activity code, unit of measure, currency ({currency}), and the actual work date against the approved validity window shown in the Rate Schedule table below.",
            ),
        ),
    ),
    "c02_premiums_policy": ContentBlock(
        "c02_premiums_policy",
        (
            (
                "Overtime, weekend, holiday, or emergency call-out premiums are strictly prohibited unless explicitly listed in an approved Premiums table row with a valid written authorization reference. Absent such entry, all approved eligible work is billed strictly at the standard base rate.",
            ),
        ),
    ),
    "c02_approval_validity": ContentBlock(
        "c02_approval_validity",
        (
            (
                "Rates in this card remain effective from {effective_from_display} through {effective_to_display}. Subsequent rate updates require a new approved revision or scoped amendment taking effect prospectively from its stated work-date boundary.",
            ),
        ),
    ),
    # ------------------------------------------------------------------
    # S03: Availability SLA
    # ------------------------------------------------------------------
    "s03_scope_calendar": ContentBlock(
        "s03_scope_calendar",
        (
            (
                "This Service Level Agreement ({document_id}) supplements {parent_contract_id} by defining asset-level availability KPI measurement for covered equipment ({asset_list}) at {site_list}. All operating windows, holidays, and scheduled shutdown intervals are evaluated in the explicit plant timezone ({timezone}) using operating calendar {calendar_id}.",
                "Operating window baseline: {operating_windows}.",
            ),
        ),
    ),
    "s03_metric_context": ContentBlock(
        "s03_metric_context",
        (
            (
                "Availability is evaluated independently per covered asset and calendar month rather than blended across an entire fleet, ensuring underperformance on one critical asset is not masked by another asset's uptime.",
            ),
        ),
    ),
    "s03_exclusions": ContentBlock(
        "s03_exclusions",
        (
            (
                "Approved planned shutdowns, preventive maintenance windows authorized in advance, Buyer-caused utility outages, and documented force-majeure interruptions are excluded from scheduled operating minutes when properly logged and approved. Overlapping unplanned downtime events are unioned—not summed twice—within remaining operating minutes.",
            ),
        ),
    ),
    "s03_evidence_review": ContentBlock(
        "s03_evidence_review",
        (
            (
                "Monthly SLA reviews rely on timestamped Breakdown Tickets, Work Orders, Maintenance Service Reports, and the approved SLA Performance and Downtime Report detailing every outage interval, reason code, and approved exclusion reference.",
            ),
        ),
    ),
    "s03_remedies_dispute": ContentBlock(
        "s03_remedies_dispute",
        (
            (
                "Any KPI service credit or remediation obligation applies strictly as defined in approved Credit Bands or separate written commercial agreement. Where outage attribution or exclusion approval is disputed, the parties shall review underlying timestamp logs prior to posting any financial adjustment.",
            ),
        ),
    ),
    # ------------------------------------------------------------------
    # G05: Equipment Purchase Agreement
    # ------------------------------------------------------------------
    "g05_scope_register": ContentBlock(
        "g05_scope_register",
        (
            (
                "This Equipment Purchase Agreement ({document_id}) governs the supply, delivery, installation support, acceptance testing, commissioning, and warranty handover of the capital equipment identified in the Equipment Register below between {buyer_name} ('Buyer') and {supplier_name} ('Supplier').",
                "Covered asset scope includes serial-numbered equipment, associated technical manuals, control drawings, standard safety guards, and installation documentation delivered to {site_list}.",
            ),
        ),
    ),
    "g05_specifications": ContentBlock(
        "g05_specifications",
        (
            (
                "Equipment must conform to the approved technical specification, nameplate ratings, electrical/mechanical interface standards, and safety certifications referenced in Buyer's procurement specification. Substitutions of major sub-components require prior written Buyer engineering approval.",
            ),
        ),
    ),
    "g05_delivery_logistics": ContentBlock(
        "g05_delivery_logistics",
        (
            (
                "Supplier shall package and transport each equipment unit in export-grade protective crating suitable for rigging and unloading at {site_list}. Shipping documentation must specify equipment model, serial number, gross weight, lifting points, and Purchase Order reference. Buyer shall verify site access and utility readiness prior to scheduled installation.",
            ),
        ),
    ),
    "g05_installation_readiness": ContentBlock(
        "g05_installation_readiness",
        (
            (
                "Installation, alignment, leveling, and control integration shall be executed by qualified personnel in accordance with Buyer's plant safety standards and Supplier's documented installation manual. Any site-readiness prerequisite discovered prior to hook-up shall be logged jointly and tracked to resolution.",
            ),
        ),
    ),
    "g05_acceptance_testing": ContentBlock(
        "g05_acceptance_testing",
        (
            (
                "Prior to final handover, the parties shall perform formal Site Acceptance Testing (SAT) verifying functional performance, safety interlocks, rated output, and reliability against the acceptance criteria listed in the Equipment Register. Test results, observed values, and sign-off decisions are recorded on the Asset Commissioning Certificate.",
            ),
        ),
    ),
    "g05_commissioning_record": ContentBlock(
        "g05_commissioning_record",
        (
            (
                "Commissioning is achieved solely upon execution of a dated, signed Commissioning Certificate confirming successful acceptance testing and safe operational release. As of the issue date of this Agreement ({issued_on_display}), commissioning represents a future milestone event to be evidenced separately once site testing concludes—not a completed historical fact.",
            ),
        ),
    ),
    "g05_milestone_billing": ContentBlock(
        "g05_milestone_billing",
        (
            (
                "Where an approved milestone billing schedule is attached, each payment milestone becomes eligible for invoicing solely upon documented completion and written Buyer acceptance of the corresponding deliverable identifier and acceptance criteria. Partial or unverified milestone completion does not trigger billing entitlement.",
            ),
        ),
    ),
    "g05_warranty_reference": ContentBlock(
        "g05_warranty_reference",
        (
            (
                "Detailed defect coverage, start-event boundaries, excluded causes, claim notice deadlines, and approved repair/replacement remedies for the covered equipment are governed by the incorporated Warranty and Cost Recovery Agreement ({warranty_ref}). Warranty obligations survive expiration of the purchase agreement term for the full approved coverage duration.",
            ),
        ),
    ),
    "g05_handover_docs": ContentBlock(
        "g05_handover_docs",
        (
            (
                "Upon handover, Supplier shall furnish complete as-built electrical and mechanical schematics, operation and maintenance manuals, recommended spare-parts lists, calibration certificates, and operator training attendance records for the delivered asset serial number(s).",
            ),
        ),
    ),
    # ------------------------------------------------------------------
    # C05: Warranty and Cost Recovery Agreement
    # ------------------------------------------------------------------
    "c05_coverage_start": ContentBlock(
        "c05_coverage_start",
        (
            (
                "This Warranty and Cost Recovery Agreement ({document_id}) supplements Equipment Purchase Agreement {parent_contract_id} between {buyer_name} and {supplier_name}. It establishes enforceable, asset-specific defect coverage for {asset_list} anchored to the documented {warranty_start_event} event.",
                "Because the warranty period runs from the documented start event rather than invoice date alone, exact coverage boundaries are established by the executed Asset Register and Commissioning Certificate once completed.",
            ),
        ),
    ),
    "c05_causes_and_exclusions": ContentBlock(
        "c05_causes_and_exclusions",
        (
            (
                "Covered causes: {covered_causes_text}.",
                "Excluded causes: {excluded_causes_text}. Normal wear-and-tear consumables and failures resulting from unauthorized modification or operation outside rated specifications are excluded unless expressly approved otherwise in writing.",
            ),
        ),
    ),
    "c05_notice_evidence": ContentBlock(
        "c05_notice_evidence",
        (
            (
                "To initiate a warranty claim, Buyer shall submit written notice citing the asset identifier, serial number, failure date/time, operating context, observed symptoms, and supporting diagnostic photographs or maintenance logs within the agreed notice deadline after discovery.",
            ),
        ),
    ),
    "c05_attribution_approval": ContentBlock(
        "c05_attribution_approval",
        (
            (
                "Following notice, the parties conduct a technical failure investigation to determine whether the defect is supplier-attributable and free of applicable exclusions. Claims remain in review status until attribution and the selected remedy path are formally approved in writing.",
            ),
        ),
    ),
    "c05_remedy_context": ContentBlock(
        "c05_remedy_context",
        (
            (
                "Approved remedies follow the exclusive path designated for each confirmed claim: repair or accepted replacement of the defective equipment or component. Monetary settlement or credit applies strictly where separately approved in writing—never automatically merely because a claim notice was filed.",
            ),
        ),
    ),
    "c05_closure_survival": ContentBlock(
        "c05_closure_survival",
        (
            (
                "A warranty claim closes only upon documented Buyer acceptance of the completed repair, replacement, or separately approved settlement discharge. Warranty coverage that extends beyond the parent purchase agreement's nominal expiry date expressly survives until the end of the approved coverage window.",
            ),
        ),
    ),
}


def render_content_block(block_id: str, context: dict[str, Any], seed: int, doc_id: str) -> list[str]:
    """Select a deterministic wording option and substitute named parameters."""
    block = CONTENT_BLOCKS.get(block_id)
    if block is None:
        raise DocumentMakerError("R10_UNKNOWN_CONTENT_BLOCK", f"Unknown content block '{block_id}'")
    idx = deterministic_pick_index(seed, f"block:{doc_id}:{block_id}", len(block.paragraphs_options))
    raw_paras = block.paragraphs_options[idx]
    rendered: list[str] = []
    for p in raw_paras:
        try:
            rendered.append(p.format_map(context))
        except KeyError as exc:
            raise DocumentMakerError(
                "R11_MISSING_BLOCK_PARAM",
                f"Content block '{block_id}' in '{doc_id}' missing required context parameter {exc}",
            ) from exc
    return rendered
