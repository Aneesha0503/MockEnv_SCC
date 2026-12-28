"""Contractual consistency and compatibility validator (SEL01–SEL12 + document hygiene)."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Any

from app.doc_maker.models import DocumentMakerError, LibraryIndex, parse_iso_date, to_decimal

SUPPORTED_CURRENCIES = frozenset({"INR", "USD", "EUR", "GBP", "JPY"})
SUPPORTED_UOMS = frozenset({"EA", "PCS", "KG", "MT", "L", "M", "SET", "HOUR", "HR", "DAY", "MONTH", "LOT", "UNIT"})
FORBIDDEN_VISIBLE_TERMS = re.compile(
    r"\b(mock|synthetic|dummy|fake|simulated|test_answer|oracle|fixture)\b",
    re.IGNORECASE,
)


def _check_date_range(start: str | date, end_excl: str | date | None, label: str) -> tuple[date, date | None]:
    s = parse_iso_date(start, f"{label}.effective_from")
    if end_excl is None or end_excl == "":
        return s, None
    e = parse_iso_date(end_excl, f"{label}.effective_to_exclusive")
    if e <= s:
        raise DocumentMakerError(
            "SEL10_INVALID_DATE_RANGE",
            f"{label}: end date ({e}) must be strictly after start date ({s})",
        )
    return s, e


def _check_currency(currency: str, label: str) -> str:
    cur = str(currency or "").strip().upper()
    if cur not in SUPPORTED_CURRENCIES:
        raise DocumentMakerError(
            "SEL12_UNSUPPORTED_CURRENCY",
            f"{label}: unsupported or missing currency {currency!r}. Supported: {sorted(SUPPORTED_CURRENCIES)}",
        )
    return cur


def _check_uom(uom: str, label: str) -> str:
    u = str(uom or "").strip().upper()
    if u not in SUPPORTED_UOMS:
        raise DocumentMakerError(
            "SEL12_UNSUPPORTED_UOM",
            f"{label}: unsupported or missing UOM {uom!r}. Supported: {sorted(SUPPORTED_UOMS)}",
        )
    return u


def _intervals_overlap(a_start: date, a_end: date, b_start: date, b_end: date) -> bool:
    return a_start < b_end and b_start < a_end


def validate_contract_config(config: dict[str, Any], libs: LibraryIndex) -> list[str]:
    """Validate SEL01–SEL12 on a business configuration before composition.

    Returns a list of non-fatal warnings; raises DocumentMakerError on any violation.
    """
    warnings: list[str] = []

    # Required top-level identity & term
    for req in ("pack_id", "pack_type", "buyer", "supplier", "term", "documents"):
        if req not in config or not config[req]:
            raise DocumentMakerError("SEL11_MISSING_CONFIG_FIELD", f"Missing required config field: '{req}'")

    buyer = config["buyer"]
    supplier = config["supplier"]
    for side_name, side in (("buyer", buyer), ("supplier", supplier)):
        for f in ("party_id", "legal_name"):
            if not side.get(f):
                raise DocumentMakerError("SEL11_MISSING_PARTY_FIELD", f"{side_name}.{f} is required")

    term_start, term_end = _check_date_range(
        config["term"]["effective_from"],
        config["term"].get("effective_to_exclusive"),
        "term",
    )

    currency = _check_currency(config.get("currency", ""), "config.currency")
    docs = config["documents"]
    doc_ids = {d["doc_id"] for d in docs}
    if len(doc_ids) != len(docs):
        raise DocumentMakerError("SEL10_DUPLICATE_DOC_ID", "Duplicate doc_id found in config.documents")

    # SEL10: Approval status, parent refs, and date bounds per document
    docs_by_id = {d["doc_id"]: d for d in docs}
    for doc in docs:
        did = doc["doc_id"]
        d_start, d_end = _check_date_range(
            doc["effective_from"], doc.get("effective_to_exclusive"), f"document[{did}]"
        )
        parent = doc.get("parent_doc_id")
        if parent is not None and parent not in docs_by_id:
            raise DocumentMakerError(
                "SEL10_BROKEN_PARENT_REF",
                f"Document '{did}' references unknown parent_doc_id '{parent}'",
            )
        status = str(doc.get("approval_status", "")).strip()
        if not status:
            raise DocumentMakerError("SEL10_MISSING_APPROVAL_STATUS", f"Document '{did}' lacks approval_status")
        if status.lower() in {"pending", "draft", "unknown"}:
            warnings.append(f"Document '{did}' has non-approved status '{status}'; status is preserved as-is.")
        if term_end is not None and d_end is not None and doc.get("profile_id") not in {"C05"}:
            if d_start < term_start or d_end > term_end:
                warnings.append(
                    f"Document '{did}' validity ({d_start}..{d_end}) extends outside pack term ({term_start}..{term_end})."
                )

    # Check selected clause maturity & exclusivity (R04, R06, SEL01-SEL10)
    allow_candidate = bool(config.get("allow_candidate_variants", False))
    active_by_family_scope: dict[tuple[str, str], str] = {}
    selected_variants: set[str] = set()

    for doc in docs:
        for cl in doc.get("clauses", []):
            vid = cl["variant_id"]
            if vid not in libs.variants_by_id:
                raise DocumentMakerError("R04_UNKNOWN_VARIANT", f"Unknown semantic variant '{vid}' in '{doc['doc_id']}'")
            vmeta = libs.variants_by_id[vid]
            maturity = vmeta["maturity"]
            if maturity == "deferred":
                raise DocumentMakerError(
                    "R04_DEFERRED_VARIANT",
                    f"Variant '{vid}' is deferred and cannot be activated in Document Maker.",
                )
            if maturity != "pilot" and not allow_candidate:
                raise DocumentMakerError(
                    "R04_UNVERIFIED_VARIANT",
                    f"Variant '{vid}' has maturity '{maturity}'. Only pilot variants are enabled by default.",
                )
            # SEL11: Required semantic parameters must be supplied
            supplied_params = cl.get("parameters", {})
            for pname, pspec in vmeta["parameters"].items():
                if pspec.get("required", True) and (pname not in supplied_params or supplied_params[pname] in (None, "")):
                    raise DocumentMakerError(
                        "SEL11_MISSING_CLAUSE_PARAM",
                        f"Variant '{vid}' in '{doc['doc_id']}' missing required parameter '{pname}'",
                    )
            # R06: Mutually exclusive variants within same family and scope
            scope_key = str(cl.get("scope", "GLOBAL")).strip()
            fam_id = vmeta["family_id"]
            prev_vid = active_by_family_scope.get((fam_id, scope_key))
            if prev_vid is not None and prev_vid != vid:
                raise DocumentMakerError(
                    "SEL_EXCLUSIVITY_CONFLICT",
                    f"Conflicting variants '{prev_vid}' and '{vid}' in family '{fam_id}' for scope '{scope_key}'",
                )
            active_by_family_scope[(fam_id, scope_key)] = vid
            selected_variants.add(vid)

    # SEL01: Price schedule rows — currency, UOM, Decimal, scope, and no conflicting overlaps
    price_rows = config.get("schedules", {}).get("price_rows", [])
    if price_rows:
        seen_ids: set[str] = set()
        by_scope: dict[tuple[str, str, str, str], list[tuple[str, date, date, str, str | None, str]]] = {}
        for row in price_rows:
            rid = row.get("price_row_id")
            if not rid or rid in seen_ids:
                raise DocumentMakerError("SEL01_BAD_PRICE_ROW_ID", f"Duplicate or missing price_row_id: {rid!r}")
            seen_ids.add(rid)
            _check_currency(row.get("currency", ""), f"price_row[{rid}]")
            if row.get("currency", "").upper() != currency:
                raise DocumentMakerError(
                    "SEL12_MIXED_CURRENCY",
                    f"price_row[{rid}] currency {row.get('currency')} does not match pack currency {currency}",
                )
            uom = _check_uom(row.get("uom", ""), f"price_row[{rid}]")
            rate = to_decimal(row.get("rate"), f"price_row[{rid}].rate")
            if rate <= Decimal("0"):
                raise DocumentMakerError("SEL01_NON_POSITIVE_RATE", f"price_row[{rid}] rate must be > 0, got {rate}")
            p_start, p_end = _check_date_range(row["from"], row["to_exclusive"], f"price_row[{rid}]")
            if p_end is None:
                raise DocumentMakerError("SEL01_OPEN_PRICE_END", f"price_row[{rid}] must define to_exclusive")
            prod = str(row.get("product_id", "")).strip()
            rev = str(row.get("part_revision", "")).strip()
            site = str(row.get("site_id", "")).strip()
            if not (prod and rev and site):
                raise DocumentMakerError(
                    "SEL01_MISSING_PRICE_SCOPE",
                    f"price_row[{rid}] must specify product_id, part_revision, and site_id",
                )
            basis = str(row.get("basis", "")).strip()
            sup = row.get("supersedes_row_id")
            key = (prod, rev, site, uom)
            for other_id, os_, oe_, obasis, osup, odoc in by_scope.get(key, []):
                if _intervals_overlap(p_start, p_end, os_, oe_):
                    # Only allowed if one explicitly supersedes the other and they aren't same-document conflict
                    if sup != other_id and osup != rid:
                        raise DocumentMakerError(
                            "SEL01_CONFLICTING_PRICE_ROWS",
                            f"Overlapping conflicting price rows '{other_id}' ({odoc}) and '{rid}' ({row.get('document')}) "
                            f"for {prod}/{rev}/{site}/{uom} between {max(p_start, os_)} and {min(p_end, oe_)}",
                        )
                    if obasis != basis:
                        raise DocumentMakerError(
                            "SEL01_CONFLICTING_PRICE_BASIS",
                            f"Price rows '{other_id}' ({obasis}) and '{rid}' ({basis}) conflict in basis event",
                        )
            by_scope.setdefault(key, []).append((rid, p_start, p_end, basis, sup, str(row.get("document", ""))))

    # SEL01: Check original-vs-amended isolation in document refs
    amendments = [d for d in docs if d.get("profile_id") == "L01"]
    for am in amendments:
        target_doc_id = am.get("parent_doc_id")
        if not target_doc_id or target_doc_id not in docs_by_id:
            raise DocumentMakerError("SEL10_AMENDMENT_NO_TARGET", f"Amendment '{am['doc_id']}' has no valid parent_doc_id")
        target_doc = docs_by_id[target_doc_id]
        am_eff = parse_iso_date(am["effective_from"], f"amendment[{am['doc_id']}].effective_from")
        tgt_eff = parse_iso_date(target_doc["effective_from"], f"document[{target_doc_id}].effective_from")
        if am_eff < tgt_eff:
            raise DocumentMakerError(
                "SEL10_AMENDMENT_BEFORE_PARENT",
                f"Amendment '{am['doc_id']}' ({am_eff}) cannot take effect before parent '{target_doc_id}' ({tgt_eff})",
            )
        for rid in am.get("amends_row_ids", []):
            matching = [r for r in price_rows if r.get("supersedes_row_id") == rid]
            if not matching:
                raise DocumentMakerError(
                    "SEL01_AMENDMENT_ROW_MISSING",
                    f"Amendment '{am['doc_id']}' targets row '{rid}' but no superseding row exists in price_rows",
                )

    # SEL04 / SEL05: Service rates
    service_rates = config.get("schedules", {}).get("service_rates", [])
    if service_rates:
        billing_model = str(config.get("schedules", {}).get("billing", {}).get("model", "TIME_AND_MATERIALS")).upper()
        seen_rids: set[str] = set()
        for row in service_rates:
            rid = row.get("rate_id")
            if not rid or rid in seen_rids:
                raise DocumentMakerError("SEL04_BAD_RATE_ID", f"Duplicate or missing rate_id: {rid!r}")
            seen_rids.add(rid)
            _check_currency(row.get("currency", ""), f"service_rate[{rid}]")
            if row.get("currency", "").upper() != currency:
                raise DocumentMakerError(
                    "SEL12_MIXED_CURRENCY",
                    f"service_rate[{rid}] currency does not match pack currency {currency}",
                )
            uom = _check_uom(row.get("uom", ""), f"service_rate[{rid}]")
            if billing_model == "TIME_AND_MATERIALS" and uom not in {"HOUR", "HR"}:
                raise DocumentMakerError(
                    "SEL04_BILLING_UOM_MISMATCH",
                    f"TIME_AND_MATERIALS service rate '{rid}' must use HOUR/HR UOM, got {uom}",
                )
            r = to_decimal(row.get("rate"), f"service_rate[{rid}].rate")
            if r <= Decimal("0"):
                raise DocumentMakerError("SEL04_NON_POSITIVE_RATE", f"service_rate[{rid}] rate must be > 0")
            _check_date_range(row["from"], row["to_exclusive"], f"service_rate[{rid}]")

    # SEL06: Staffing grain & SLA target
    sla = config.get("schedules", {}).get("sla")
    if sla:
        tz = sla.get("timezone")
        if not tz:
            raise DocumentMakerError("SEL12_MISSING_TIMEZONE", "SLA schedule requires explicit timezone")
        tgt = to_decimal(sla.get("target_pct"), "sla.target_pct")
        if tgt <= Decimal("0") or tgt > Decimal("100"):
            raise DocumentMakerError("SEL06_INVALID_SLA_TARGET", f"SLA target_pct must be in (0, 100], got {tgt}")

    # SEL07 / SEL09: Rebate schedule
    rebate = config.get("schedules", {}).get("rebate")
    if rebate:
        _check_date_range(rebate["period_from"], rebate["period_to_exclusive"], "rebate")
        thr = to_decimal(rebate.get("threshold"), "rebate.threshold")
        pct = to_decimal(rebate.get("rate_pct"), "rebate.rate_pct")
        if thr <= Decimal("0"):
            raise DocumentMakerError("SEL07_INVALID_THRESHOLD", "Rebate threshold must be > 0")
        if pct <= Decimal("0") or pct > Decimal("100"):
            raise DocumentMakerError("SEL07_INVALID_RATE_PCT", f"Rebate rate_pct must be in (0, 100], got {pct}")
        method = str(rebate.get("method", "RETROSPECTIVE")).upper()
        if method not in {"RETROSPECTIVE", "INCREMENTAL"}:
            raise DocumentMakerError("SEL07_INVALID_METHOD", f"Unsupported rebate method: {method}")
        if rebate.get("currency"):
            _check_currency(rebate["currency"], "rebate.currency")
        # R07: Cross-clause dependency — rebate doc requires RC01 & RC02
        if "RC01-V01" not in selected_variants:
            raise DocumentMakerError(
                "R07_MISSING_REBATE_CLAUSE",
                "Rebate schedule requires semantic clause RC01-V01 (threshold and rate).",
            )
        if "RC02-V01" not in selected_variants:
            raise DocumentMakerError(
                "R07_MISSING_SETTLEMENT_CLAUSE",
                "Rebate schedule requires semantic clause RC02-V01 (credit settlement and discharge).",
            )

    # SEL08: Warranty schedule
    warranty = config.get("schedules", {}).get("warranty")
    if warranty:
        months = int(warranty.get("warranty_months", 0))
        notice = int(warranty.get("notice_days", 0))
        remedy_days = int(warranty.get("remedy_days", 0))
        if months <= 0 or notice <= 0 or remedy_days <= 0:
            raise DocumentMakerError("SEL08_INVALID_WARRANTY_PERIOD", "Warranty months, notice_days, and remedy_days must be > 0")
        if not warranty.get("start_event"):
            raise DocumentMakerError("SEL08_MISSING_START_EVENT", "Warranty schedule must declare start_event")
        if warranty.get("commissioned_on"):
            c_date = parse_iso_date(warranty["commissioned_on"], "warranty.commissioned_on")
            for doc in docs:
                if doc.get("profile_id") in {"G05", "C05"}:
                    issued = parse_iso_date(doc["issued_on"], f"document[{doc['doc_id']}].issued_on")
                    if c_date > issued:
                        warnings.append(
                            f"Warranty commissioned_on ({c_date}) is after document '{doc['doc_id']}' issue date ({issued}); "
                            "document text will treat commissioning as a future milestone event, not already completed."
                        )

    return warnings


def validate_no_forbidden_visible_terms(payload: dict[str, Any], doc_id: str) -> None:
    """Ensure no internal/test words ('mock', 'synthetic', 'dummy', etc.) appear in visible document output."""
    hits: list[str] = []

    def _scan(value: Any, path: str) -> None:
        if isinstance(value, str):
            m = FORBIDDEN_VISIBLE_TERMS.search(value)
            if m:
                hits.append(f"{path}: '{m.group(0)}'")
        elif isinstance(value, dict):
            for k, v in value.items():
                _scan(v, f"{path}.{k}")
        elif isinstance(value, list):
            for i, v in enumerate(value):
                _scan(v, f"{path}[{i}]")

    _scan(payload, doc_id)
    if hits:
        raise DocumentMakerError(
            "HYGIENE_FORBIDDEN_LABEL",
            f"Document '{doc_id}' contains forbidden visible internal labels: {', '.join(hits[:5])}",
            details=[{"path": h} for h in hits],
        )


def validate_rendered_text(text: str, doc_id: str, required_substrings: list[str] | None = None) -> None:
    """Verify rendered output has no unresolved markers and preserves required key references."""
    if "{{" in text or "}}" in text:
        raise DocumentMakerError("UNRESOLVED_MARKER", f"Document '{doc_id}' contains unresolved template markers")
    for req in required_substrings or []:
        if req and req not in text:
            raise DocumentMakerError(
                "MISSING_REQUIRED_REFERENCE",
                f"Document '{doc_id}' missing expected reference '{req}' in rendered text",
            )
