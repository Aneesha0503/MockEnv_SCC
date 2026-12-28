"""Declarative state-machine catalogue for Phase 2 Business Stories (BS-01..BS-08)."""

from __future__ import annotations

from typing import Any

STORY_CATALOG: dict[str, dict[str, Any]] = {
    "BS-01": {
        "story_type": "BS-01",
        "name": "Goods Procurement & Scoped Amendment",
        "domain": "Goods",
        "applicable_profiles": ["G01", "C01", "L01"],
        "systems": ["CLM", "ERP", "QMS", "DMS"],
        "initial_state": "PLANNED",
        "terminal_states": ["PAID"],
        "transitions": [
            {"trigger": "ISSUE_PO", "from": ["PLANNED"], "to": "PO_ISSUED", "evidence": "E01", "desc": "Issue purchase order against active price schedule"},
            {"trigger": "SEND_ASN", "from": ["PO_ISSUED"], "to": "ASN_SENT", "evidence": "E03", "desc": "Supplier sends advance shipping notice"},
            {"trigger": "RECEIVE_GOODS", "from": ["PO_ISSUED", "ASN_SENT"], "to": "RECEIVED", "evidence": "E04", "desc": "Record goods receipt at receiving plant"},
            {"trigger": "COMPLETE_INSPECTION", "from": ["RECEIVED"], "to": "INSPECTED", "evidence": "E05", "desc": "Record incoming inspection disposition"},
            {"trigger": "ISSUE_INVOICE", "from": ["INSPECTED", "RECEIVED"], "to": "INVOICED", "evidence": "E11", "desc": "Supplier submits invoice"},
            {"trigger": "PLACE_AP_HOLD", "from": ["INVOICED"], "to": "HELD", "evidence": "E12", "desc": "Place invoice on AP hold pending review"},
            {"trigger": "RESOLVE_HOLD", "from": ["HELD"], "to": "INVOICED", "evidence": "E12", "desc": "Release AP hold after resolution"},
            {"trigger": "RECORD_PAYMENT", "from": ["INVOICED"], "to": "PAID", "evidence": "E12", "desc": "Post payment and close lifecycle"},
        ],
    },
    "BS-02": {
        "story_type": "BS-02",
        "name": "Quality Assurance, Certificates & Deviations",
        "domain": "Quality",
        "applicable_profiles": ["G01", "G06"],
        "systems": ["QMS", "ERP", "DMS"],
        "initial_state": "RECEIVED",
        "terminal_states": ["CLOSED"],
        "transitions": [
            {"trigger": "ATTACH_CERTIFICATE", "from": ["RECEIVED"], "to": "DOC_CHECK", "evidence": "E06", "desc": "Attach batch material test report / certificate"},
            {"trigger": "COMPLETE_INSPECTION", "from": ["RECEIVED", "DOC_CHECK"], "to": "INSPECTED", "evidence": "E05", "desc": "Record accepted/rejected/held quantities"},
            {"trigger": "OPEN_DEVIATION", "from": ["INSPECTED"], "to": "DEVIATION_REQUESTED", "evidence": "E08", "desc": "Submit supplier deviation request"},
            {"trigger": "DECIDE_DEVIATION", "from": ["DEVIATION_REQUESTED"], "to": "DEVIATION_DECIDED", "evidence": "E08", "desc": "Approve or deny deviation"},
            {"trigger": "OPEN_NCR", "from": ["INSPECTED", "DEVIATION_DECIDED"], "to": "NCR_OPEN", "evidence": "E07", "desc": "Open nonconformance report"},
            {"trigger": "SUBMIT_8D_CAPA", "from": ["NCR_OPEN"], "to": "CLOSED", "evidence": "E09", "desc": "Submit and verify 8D corrective action"},
            {"trigger": "CLOSE_LOT", "from": ["INSPECTED", "DEVIATION_DECIDED"], "to": "CLOSED", "evidence": None, "desc": "Close quality lot disposition"},
        ],
    },
    "BS-03": {
        "story_type": "BS-03",
        "name": "Nonconformance Rejection & Replacement Remedy",
        "domain": "Replacement",
        "applicable_profiles": ["G06"],
        "systems": ["QMS", "ERP", "DMS"],
        "initial_state": "NCR_OPEN",
        "terminal_states": ["CLOSED"],
        "transitions": [
            {"trigger": "ACKNOWLEDGE_NCR", "from": ["NCR_OPEN"], "to": "ACKNOWLEDGED", "evidence": "E07", "desc": "Supplier acknowledges NCR (starts remedy clock)"},
            {"trigger": "RECEIVE_REPLACEMENT", "from": ["ACKNOWLEDGED", "PARTIALLY_REPLACED"], "to": "PARTIALLY_REPLACED", "evidence": "E10", "desc": "Record partial replacement delivery"},
            {"trigger": "COMPLETE_REPLACEMENT", "from": ["ACKNOWLEDGED", "PARTIALLY_REPLACED", "OVERDUE"], "to": "FULLY_REPLACED", "evidence": "E10", "desc": "Receive final replacement quantity"},
            {"trigger": "MARK_OVERDUE", "from": ["ACKNOWLEDGED", "PARTIALLY_REPLACED"], "to": "OVERDUE", "evidence": None, "desc": "Mark open replacement past deadline"},
            {"trigger": "CLOSE_REPLACEMENT", "from": ["FULLY_REPLACED"], "to": "CLOSED", "evidence": "E05", "desc": "Accept replacement and close NCR remedy"},
        ],
    },
    "BS-04": {
        "story_type": "BS-04",
        "name": "T&M Maintenance Services & Staffing",
        "domain": "Services",
        "applicable_profiles": ["S01", "S02", "S05", "C02"],
        "systems": ["EAM", "WFM", "ERP", "CLM", "DMS"],
        "initial_state": "SCHEDULED",
        "terminal_states": ["PAID"],
        "transitions": [
            {"trigger": "OPEN_WORK_ORDER", "from": ["SCHEDULED"], "to": "WO_OPEN", "evidence": "E16", "desc": "Open maintenance work order for asset"},
            {"trigger": "ASSIGN_ROSTER", "from": ["WO_OPEN"], "to": "IN_PROGRESS", "evidence": "E19", "desc": "Assign shift roster & authorized substitutes"},
            {"trigger": "SUBMIT_TIMESHEETS", "from": ["IN_PROGRESS"], "to": "TIME_SUBMITTED", "evidence": "E18", "desc": "Submit technician timesheets"},
            {"trigger": "APPROVE_TIME", "from": ["TIME_SUBMITTED"], "to": "TIME_APPROVED", "evidence": "E18", "desc": "Approve eligible work hours"},
            {"trigger": "ACCEPT_SERVICE_REPORT", "from": ["TIME_APPROVED"], "to": "SERVICE_ACCEPTED", "evidence": "E17", "desc": "Accept completed maintenance service report"},
            {"trigger": "POST_SES", "from": ["SERVICE_ACCEPTED"], "to": "SES_POSTED", "evidence": "E20", "desc": "Post Service Entry Sheet"},
            {"trigger": "ISSUE_SERVICE_INVOICE", "from": ["SES_POSTED", "TIME_APPROVED"], "to": "INVOICED", "evidence": "E11", "desc": "Submit service invoice"},
            {"trigger": "ADD_LATE_APPROVALS", "from": ["INVOICED", "SES_POSTED"], "to": "INVOICED", "evidence": "E18", "desc": "Record late arriving time approvals"},
            {"trigger": "RECORD_PAYMENT", "from": ["INVOICED"], "to": "PAID", "evidence": "E12", "desc": "Pay service invoice and close"},
        ],
    },
    "BS-05": {
        "story_type": "BS-05",
        "name": "Asset Availability SLA & Downtime Review",
        "domain": "SLA",
        "applicable_profiles": ["S03"],
        "systems": ["EAM", "ERP", "DMS"],
        "initial_state": "PERIOD_OPEN",
        "terminal_states": ["CLOSED"],
        "transitions": [
            {"trigger": "LOG_PLANNED_SHUTDOWN", "from": ["PERIOD_OPEN", "LOGGING_EVENTS"], "to": "LOGGING_EVENTS", "evidence": "E16", "desc": "Log approved planned shutdown exclusion"},
            {"trigger": "LOG_BREAKDOWN_OUTAGE", "from": ["PERIOD_OPEN", "LOGGING_EVENTS"], "to": "LOGGING_EVENTS", "evidence": "E16", "desc": "Log unplanned breakdown outage interval"},
            {"trigger": "CLOSE_SLA_PERIOD", "from": ["PERIOD_OPEN", "LOGGING_EVENTS"], "to": "UNDER_REVIEW", "evidence": "E21", "desc": "Close month and publish SLA downtime report"},
            {"trigger": "MARK_TARGET_MET", "from": ["UNDER_REVIEW"], "to": "CLOSED", "evidence": "E21", "desc": "Close SLA review with target met"},
            {"trigger": "ISSUE_SERVICE_CREDIT", "from": ["UNDER_REVIEW"], "to": "CLOSED", "evidence": "E13", "desc": "Issue SLA service credit memo and close"},
        ],
    },
    "BS-06": {
        "story_type": "BS-06",
        "name": "Annual Volume Rebate & Recovery",
        "domain": "Rebate",
        "applicable_profiles": ["C03"],
        "systems": ["ERP", "CLM", "DMS"],
        "initial_state": "ACCUMULATING",
        "terminal_states": ["FULLY_APPLIED"],
        "transitions": [
            {"trigger": "CLOSE_REBATE_PERIOD", "from": ["ACCUMULATING"], "to": "PERIOD_CLOSED", "evidence": "E22", "desc": "Close annual rebate measurement period"},
            {"trigger": "OPEN_CLAIM", "from": ["PERIOD_CLOSED"], "to": "CLAIM_OPENED", "evidence": "E22", "desc": "Open rebate claim with statement"},
            {"trigger": "APPROVE_CLAIM", "from": ["CLAIM_OPENED"], "to": "CLAIM_APPROVED", "evidence": None, "desc": "Record approved rebate claim amount"},
            {"trigger": "AGREE_SETTLEMENT", "from": ["CLAIM_APPROVED"], "to": "SETTLED", "evidence": None, "desc": "Execute settlement agreement"},
            {"trigger": "ISSUE_CREDIT", "from": ["SETTLED"], "to": "CREDIT_ISSUED", "evidence": "E13", "desc": "Issue supplier credit memo"},
            {"trigger": "APPLY_PARTIAL_CREDIT", "from": ["CREDIT_ISSUED", "PARTIALLY_APPLIED"], "to": "PARTIALLY_APPLIED", "evidence": "E13", "desc": "Apply partial credit to open invoice"},
            {"trigger": "APPLY_FULL_CREDIT", "from": ["CREDIT_ISSUED", "PARTIALLY_APPLIED"], "to": "FULLY_APPLIED", "evidence": "E13", "desc": "Apply remaining credit and discharge settlement"},
        ],
    },
    "BS-07": {
        "story_type": "BS-07",
        "name": "Capital Equipment Purchase & Commissioning",
        "domain": "Equipment",
        "applicable_profiles": ["G05"],
        "systems": ["ERP", "EAM", "DMS"],
        "initial_state": "ORDERED",
        "terminal_states": ["HANDED_OVER"],
        "transitions": [
            {"trigger": "DELIVER_EQUIPMENT", "from": ["ORDERED"], "to": "DELIVERED", "evidence": "E04", "desc": "Record physical equipment delivery"},
            {"trigger": "COMPLETE_INSTALLATION", "from": ["DELIVERED"], "to": "INSTALLED", "evidence": None, "desc": "Complete mechanical/electrical installation"},
            {"trigger": "RUN_SAT", "from": ["INSTALLED"], "to": "SAT_IN_PROGRESS", "evidence": "E14", "desc": "Execute site acceptance testing"},
            {"trigger": "SIGN_COMMISSIONING", "from": ["SAT_IN_PROGRESS"], "to": "COMMISSIONED", "evidence": "E14", "desc": "Sign commissioning certificate (starts warranty)"},
            {"trigger": "COMPLETE_HANDOVER", "from": ["COMMISSIONED"], "to": "HANDED_OVER", "evidence": "E14", "desc": "Hand over asset manuals and close purchase"},
        ],
    },
    "BS-08": {
        "story_type": "BS-08",
        "name": "Equipment Warranty Claims & Recovery",
        "domain": "Warranty",
        "applicable_profiles": ["C05"],
        "systems": ["EAM", "ERP", "DMS"],
        "initial_state": "COVERAGE_ACTIVE",
        "terminal_states": ["CLOSED"],
        "transitions": [
            {"trigger": "LOG_ASSET_FAILURE", "from": ["COVERAGE_ACTIVE"], "to": "FAILURE_LOGGED", "evidence": "E16", "desc": "Log equipment breakdown event"},
            {"trigger": "FILE_WARRANTY_CLAIM", "from": ["FAILURE_LOGGED"], "to": "UNDER_INVESTIGATION", "evidence": "E23", "desc": "Notify supplier and open warranty claim"},
            {"trigger": "APPROVE_REMEDY", "from": ["UNDER_INVESTIGATION"], "to": "REMEDY_IN_PROGRESS", "evidence": "E23", "desc": "Approve repair or replacement remedy"},
            {"trigger": "DENY_CLAIM", "from": ["UNDER_INVESTIGATION"], "to": "CLOSED", "evidence": "E23", "desc": "Deny claim due to exclusion and close"},
            {"trigger": "CLOSE_WARRANTY_CLAIM", "from": ["REMEDY_IN_PROGRESS"], "to": "CLOSED", "evidence": "E17", "desc": "Accept completed remedy and close claim"},
        ],
    },
}


def eligible_triggers_for_state(story_type: str, current_state: str) -> list[dict[str, Any]]:
    spec = STORY_CATALOG.get(story_type)
    if not spec:
        return []
    return [t for t in spec["transitions"] if current_state in t["from"]]
