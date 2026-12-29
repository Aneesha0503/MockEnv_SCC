"""Generate an interactive v4 Enterprise ERD with BOTH:
1. A crisp visual SVG Business ERD with swimlanes, entity boxes, and drawn FK arrows (matching KAW_Enterprise_ERD style)
2. A searchable, filterable All 149 Tables & FK Inspector drawer parsed directly from backend/migrations_v4/sql/*.sql
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
SQL_DIR = REPO_ROOT / "backend" / "migrations_v4" / "sql"
OUT_PATH = REPO_ROOT / "frontend" / "public" / "v4-erd.html"

DOMAIN_META: dict[str, dict[str, str]] = {
    "platform": {"band": "1. Foundation", "color": "#475569"},
    "organisation": {"band": "1. Foundation", "color": "#334155"},
    "commercial": {"band": "1. Foundation", "color": "#0284C7"},
    "supplier": {"band": "2. Suppliers & Contracts", "color": "#2563EB"},
    "document": {"band": "2. Suppliers & Contracts", "color": "#0369A1"},
    "contract": {"band": "2. Suppliers & Contracts", "color": "#1D4ED8"},
    "procurement": {"band": "3. Operations & Execution", "color": "#0F766E"},
    "quality": {"band": "3. Operations & Execution", "color": "#B45309"},
    "maintenance": {"band": "3. Operations & Execution", "color": "#7C3AED"},
    "finance": {"band": "4. Finance, Trade, Risk & Mail", "color": "#BE123C"},
    "trade": {"band": "4. Finance, Trade, Risk & Mail", "color": "#0D9488"},
    "risk": {"band": "4. Finance, Trade, Risk & Mail", "color": "#DC2626"},
    "communication": {"band": "4. Finance, Trade, Risk & Mail", "color": "#0369A1"},
}


def parse_sql_schema() -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    tables: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []
    append_only: set[str] = set()
    rls_tables: set[str] = set()

    for path in sorted(SQL_DIR.glob("*.sql")):
        txt = path.read_text(encoding="utf-8")
        for m in re.finditer(r"app_make_append_only\('(\w+)',\s*'(\w+)'\)", txt):
            append_only.add(f"{m.group(1)}.{m.group(2)}")
        for m in re.finditer(r"app_apply_tenant_rls\('(\w+)',\s*'(\w+)'\)", txt):
            rls_tables.add(f"{m.group(1)}.{m.group(2)}")

    for path in sorted(SQL_DIR.glob("*.sql")):
        txt = path.read_text(encoding="utf-8")
        for m in re.finditer(r"CREATE TABLE IF NOT EXISTS (\w+)\.(\w+)\s*\((.*?)\);", txt, re.S):
            schema, table, body = m.group(1), m.group(2), m.group(3)
            fqn = f"{schema}.{table}"
            cols: list[dict[str, Any]] = []
            for raw_line in body.splitlines():
                line = raw_line.strip().rstrip(",")
                if not line or line.startswith("--"):
                    continue
                upper = line.upper()
                if upper.startswith("FOREIGN KEY"):
                    fk_m = re.search(r"FOREIGN KEY\s*\(([^)]+)\)\s*REFERENCES\s+(\w+\.\w+)\s*\(([^)]+)\)", line, re.I)
                    if fk_m:
                        edges.append({"from": fqn, "to": fk_m.group(2), "cols": fk_m.group(1).strip()})
                    continue
                if upper.startswith(("PRIMARY KEY", "UNIQUE", "CHECK", "CONSTRAINT")):
                    continue
                parts = line.split()
                cname = parts[0].strip('"')
                ctype = parts[1] if len(parts) > 1 else "TEXT"
                inline_ref = re.search(r"REFERENCES\s+(\w+\.\w+)\s*\(", line, re.I)
                if inline_ref:
                    edges.append({"from": fqn, "to": inline_ref.group(1), "cols": cname})
                cols.append({
                    "name": cname,
                    "type": ctype,
                    "pk": "PRIMARY KEY" in upper,
                    "notNull": "NOT NULL" in upper or "PRIMARY KEY" in upper,
                })
            tables.append({
                "id": fqn,
                "schema": schema,
                "name": table,
                "band": DOMAIN_META.get(schema, {}).get("band", "Other"),
                "color": DOMAIN_META.get(schema, {}).get("color", "#475569"),
                "rls": fqn in rls_tables,
                "appendOnly": fqn in append_only,
                "columns": cols,
            })

    seen: set[tuple[str, str, str]] = set()
    uniq_edges: list[dict[str, str]] = []
    for e in edges:
        key = (e["from"], e["to"], e["cols"])
        if key not in seen:
            seen.add(key)
            uniq_edges.append(e)
    return tables, uniq_edges


def _box(x: int, y: int, w: int, h: int, color: str, title: str, schema: str, lines: list[str], badge: str = "") -> str:
    rows = []
    for idx, ln in enumerate(lines):
        rows.append(
            f'<text x="{x+10}" y="{y+46+idx*16}" fill="#334155" font-size="11" font-family="ui-monospace,Consolas,monospace">{ln}</text>'
        )
    badge_svg = ""
    if badge:
        bx = x + w - 58
        badge_svg = (
            f'<rect x="{bx}" y="{y+6}" width="50" height="16" rx="4" fill="#FEF3C7" stroke="#F59E0B" stroke-width="0.8"/>'
            f'<text x="{bx+25}" y="{y+18}" text-anchor="middle" fill="#92400E" font-size="9" font-weight="700">{badge}</text>'
        )
    return (
        f'<g class="svg-node" data-id="{schema}.{title}" style="cursor:pointer">'
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="#FFFFFF" stroke="{color}" stroke-width="1.8" filter="url(#shadow)"/>'
        f'<path d="M {x} {y+8} Q {x} {y} {x+8} {y} L {x+w-8} {y} Q {x+w} {y} {x+w} {y+8} L {x+w} {y+28} L {x} {y+28} Z" fill="{color}"/>'
        f'<text x="{x+10}" y="{y+19}" fill="#FFFFFF" font-size="11.5" font-weight="700" font-family="ui-monospace,Consolas,monospace">{schema}.{title}</text>'
        f'{badge_svg}'
        + "".join(rows)
        + "</g>"
    )


def _arrow(path_d: str, color: str, marker: str, lx: float, ly: float, label: str, dashed: bool = False) -> str:
    dash = ' stroke-dasharray="6,4"' if dashed else ""
    lw = max(46, len(label) * 6.5 + 14)
    return (
        f'<path d="{path_d}" fill="none" stroke="{color}" stroke-width="2"{dash} marker-end="url(#{marker})"/>'
        f'<rect x="{lx - lw/2:.1f}" y="{ly - 9:.1f}" width="{lw:.1f}" height="18" rx="4" fill="#FFFFFF" stroke="{color}" stroke-width="0.9"/>'
        f'<text x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="middle" fill="{color}" font-size="10" font-weight="700">{label}</text>'
    )


def build_svg_erd() -> str:
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="2240" height="1560" viewBox="0 0 2240 1560" font-family="Segoe UI, Arial, sans-serif">',
        '<defs>',
        '  <filter id="shadow" x="-5%" y="-5%" width="110%" height="115%"><feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#0F172A" flood-opacity="0.09"/></filter>',
        '  <marker id="arr-slate" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#475569"/></marker>',
        '  <marker id="arr-blue" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#1D4ED8"/></marker>',
        '  <marker id="arr-teal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#0F766E"/></marker>',
        '  <marker id="arr-amber" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#B45309"/></marker>',
        '  <marker id="arr-violet" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#7C3AED"/></marker>',
        '  <marker id="arr-rose" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#BE123C"/></marker>',
        '  <marker id="arr-red" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#DC2626"/></marker>',
        '  <marker id="arr-sky" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#0369A1"/></marker>',
        '</defs>',
        '<rect width="2240" height="1560" fill="#F8FAFC"/>',
        '<rect width="2240" height="90" fill="#0F2744"/>',
        '<text x="48" y="42" fill="#FFFFFF" font-size="26" font-weight="700">SCC v4.0 — Global Automotive Enterprise Data Model (Source-Side Business ERD)</text>',
        '<text x="48" y="68" fill="#CBD5E1" font-size="13.5">13 source-side schemas · 149 tables · 337 composite tenant-safe FKs · RLS (ENABLE+FORCE) · Click any box to inspect all columns &amp; links</text>',
        '<rect x="1480" y="24" width="712" height="42" rx="8" fill="#1E3A5F"/>',
        '<circle cx="1508" cy="45" r="6" fill="#64748B"/><text x="1520" y="50" fill="#E2E8F0" font-size="12">Org/Platform</text>',
        '<circle cx="1615" cy="45" r="6" fill="#3B82F6"/><text x="1627" y="50" fill="#E2E8F0" font-size="12">Suppliers/CLM</text>',
        '<circle cx="1730" cy="45" r="6" fill="#14B8A6"/><text x="1742" y="50" fill="#E2E8F0" font-size="12">Procurement</text>',
        '<circle cx="1835" cy="45" r="6" fill="#F59E0B"/><text x="1847" y="50" fill="#E2E8F0" font-size="12">Quality</text>',
        '<circle cx="1910" cy="45" r="6" fill="#8B5CF6"/><text x="1922" y="50" fill="#E2E8F0" font-size="12">Maint.</text>',
        '<circle cx="1980" cy="45" r="6" fill="#F43F5E"/><text x="1992" y="50" fill="#E2E8F0" font-size="12">Finance/FX</text>',
        '<circle cx="2075" cy="45" r="6" fill="#EF4444"/><text x="2087" y="50" fill="#E2E8F0" font-size="12">Risk/Trade ★</text>',
        # Swimlane bands
        '<rect x="32" y="114" width="2176" height="218" rx="12" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="1.5"/>',
        '<text x="52" y="140" fill="#334155" font-size="12" font-weight="800" letter-spacing="0.8">1. GLOBAL FOUNDATION  —  Tenant Boundary, Buyer Legal Entities, Sites, Timezones &amp; Commercial Catalogues</text>',

        '<rect x="32" y="358" width="2176" height="236" rx="12" fill="#EFF6FF" stroke="#BFDBFE" stroke-width="1.5"/>',
        '<text x="52" y="384" fill="#1E3A8A" font-size="12" font-weight="800" letter-spacing="0.8">2. SUPPLIER NETWORK, CONTRACTS, AMENDMENTS &amp; DOCUMENTS  —  Multi-Entity, Hybrid Lines, Authority &amp; Immutable Versions</text>',

        '<rect x="32" y="620" width="2176" height="240" rx="12" fill="#F0FDFA" stroke="#99F6E4" stroke-width="1.5"/>',
        '<text x="52" y="646" fill="#115E59" font-size="12" font-weight="800" letter-spacing="0.8">3. GOODS PURCHASE-TO-PAY, QUALITY &amp; WARRANTY  —  POs, Schedules, GRNs, Inspections, NCR/CAPA &amp; Warranty Replacements</text>',

        '<rect x="32" y="886" width="2176" height="230" rx="12" fill="#FFF1F2" stroke="#FECDD3" stroke-width="1.5"/>',
        '<text x="52" y="912" fill="#9F1239" font-size="12" font-weight="800" letter-spacing="0.8">4. FINANCE, MULTI-CURRENCY FX &amp; CREDIT RECOVERY  —  Invoices, Tax, Holds, Entitlements, Recovery Events &amp; FX Provenance</text>',

        '<rect x="32" y="1142" width="1060" height="218" rx="12" fill="#F5F3FF" stroke="#DDD6FE" stroke-width="1.5"/>',
        '<text x="52" y="1168" fill="#5B21B6" font-size="12" font-weight="800" letter-spacing="0.8">5. MAINTENANCE &amp; EAM  —  Assets, PM Plans, Work Orders &amp; Acceptance</text>',

        '<rect x="1116" y="1142" width="1092" height="218" rx="12" fill="#FEF2F2" stroke="#FECACA" stroke-width="1.8"/>',
        '<text x="1136" y="1168" fill="#991B1B" font-size="12" font-weight="800" letter-spacing="0.8">6. NEW v4 GLOBAL DOMAINS  —  Sanctions/Risk Screening, Tariffs/Trade &amp; ApexMail Communications</text>',

        '<rect x="32" y="1386" width="2176" height="140" rx="12" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="1.2"/>',
        '<text x="52" y="1414" fill="#334155" font-size="12" font-weight="800" letter-spacing="0.8">v4 ARCHITECTURAL BOUNDARY SUMMARY</text>',
        '<text x="52" y="1442" fill="#475569" font-size="12.5">• Included here (Source-Side Enterprise · 13 schemas · 149 tables): platform, organisation, commercial, supplier, document, contract, procurement, quality, maintenance, finance, trade, risk, communication.</text>',
        '<text x="52" y="1466" fill="#475569" font-size="12.5">• Excluded by design (SCC-Owned · 8 schemas · 76 tables): integration, mapping, obligation, evidence, assurance, monitoring, configuration, analytics.</text>',
        '<text x="52" y="1490" fill="#0F766E" font-size="12.5" font-weight="600">• Security &amp; Correctness: Composite (tenant_id, id) FKs, RLS ENABLE+FORCE, half-open [valid_from, valid_to) effective dating, NUMERIC money/FX (zero floats), append-only event/audit tables.</text>',
    ]

    # Band 1: Foundation
    parts += [
        _box(56, 160, 270, 140, "#475569", "tenants", "platform", ["PK id (UUID)", "tenant_key (UQ)", "default_currency (USD)", "hq_timezone", "status"]),
        _box(386, 160, 280, 140, "#334155", "legal_entities", "organisation", ["PK id | FK tenant_id", "entity_code, country", "functional_currency", "is_buyer (50+ target)"]),
        _box(726, 160, 270, 140, "#334155", "geographies", "organisation", ["PK id | FK parent_id", "global→region→country", "iso_code (ISO-3166)", "timezone, currency"]),
        _box(1056, 160, 280, 140, "#334155", "sites", "organisation", ["PK id | FK legal_entity_id", "FK geography_id", "site_type (plant/wh/rd)", "timezone (IANA)"]),
        _box(1396, 160, 270, 140, "#334155", "site_calendars", "organisation", ["PK id | FK site_id", "working_days, holidays", "valid_from .. valid_to"]),
        _box(1726, 160, 220, 140, "#0284C7", "goods_catalog_items", "commercial", ["PK id | item_code", "FK commodity_id", "base_uom, hs_code"]),
        _box(1972, 160, 214, 140, "#0284C7", "service_catalog_items", "commercial", ["PK id | service_code", "service_family", "unit_of_measure"]),
    ]
    parts += [
        _arrow("M 326 230 L 386 230", "#475569", "arr-slate", 356, 218, "1 : N"),
        _arrow("M 666 230 L 726 230", "#475569", "arr-slate", 696, 218, "region"),
        _arrow("M 996 230 L 1056 230", "#475569", "arr-slate", 1026, 218, "1 : N"),
        _arrow("M 1336 230 L 1396 230", "#475569", "arr-slate", 1366, 218, "1 : N"),
    ]

    # Band 2: Suppliers, Contracts, Amendments, Docs
    parts += [
        _box(56, 408, 250, 152, "#2563EB", "suppliers", "supplier", ["PK id | supplier_number", "parent_supplier_id", "lifecycle_status", "M:N categories", "relationships (R02)"]),
        _box(350, 408, 260, 152, "#2563EB", "supplier_legal_entities", "supplier", ["PK id | FK supplier_id", "country_code", "registration_id", "tax_id_token", "source_record_key"]),
        _box(654, 408, 250, 152, "#2563EB", "supplier_sites", "supplier", ["PK id | FK sup_le_id", "site_type, timezone", "site_approvals", "certifications (Q02)"]),
        _box(954, 408, 260, 152, "#1D4ED8", "contracts", "contract", ["PK id | contract_number", "FK governing_buyer_id", "FK primary_supplier_id", "currency, status", "3+ per supplier"]),
        _box(1262, 408, 265, 152, "#1D4ED8", "contract_versions", "contract", ["PK id | FK contract_id", "version_no (immutable)", "FK document_version_id", "signature_status", "valid_from .. valid_to"]),
        _box(1576, 408, 265, 152, "#1D4ED8", "contract_lines", "contract", ["PK id | FK version_id", "line_type (goods/svc/", "hybrid/milestone/sub)", "pricing_terms, SLA,", "warranty, quality"]),
        _box(1890, 408, 294, 152, "#1D4ED8", "contract_amendments", "contract", ["PK id | FK contract_id", "status (executed/draft/", "disputed/superseded)", "amendment_parties (A03)", "amendment_changes"]),
    ]
    parts += [
        _arrow("M 306 484 L 350 484", "#1D4ED8", "arr-blue", 328, 470, "1 : N"),
        _arrow("M 610 484 L 654 484", "#1D4ED8", "arr-blue", 632, 470, "1 : N"),
        _arrow("M 904 484 L 954 484", "#1D4ED8", "arr-blue", 929, 470, "1 : N"),
        _arrow("M 1214 484 L 1262 484", "#1D4ED8", "arr-blue", 1238, 470, "1 : N"),
        _arrow("M 1527 484 L 1576 484", "#1D4ED8", "arr-blue", 1551, 470, "1 : N"),
        _arrow("M 1084 408 L 1084 390 L 2037 390 L 2037 408", "#1D4ED8", "arr-blue", 1560, 390, "amends (1 : N)", dashed=True),
    ]

    # Band 3: Procurement & Quality
    parts += [
        _box(56, 672, 260, 152, "#0F766E", "purchase_orders", "procurement", ["PK id | po_number", "FK contract_id", "FK buyer_entity_id", "FK supplier_le_id", "currency, status"]),
        _box(366, 672, 260, 152, "#0F766E", "purchase_order_lines", "procurement", ["PK id | FK po_id", "FK contract_line_id", "line_type, quantity", "unit_price, line_total", "po_schedules (L02)"]),
        _box(676, 672, 260, 152, "#0F766E", "goods_receipt_lines", "procurement", ["PK id | FK receipt_id", "FK po_line_id", "received / accepted", "rejected / quarantined", "returns (G03)"]),
        _box(996, 672, 260, 152, "#B45309", "inspections", "quality", ["PK id | inspection_no", "FK receipt_line_id", "result (pass/fail)", "measurements", "source: ApexQMS"]),
        _box(1310, 672, 260, 152, "#B45309", "nonconformance_reports", "quality", ["PK id | ncr_no", "FK inspection_id", "severity, defect_code", "corrective_actions", "(CAPA)"]),
        _box(1624, 672, 260, 152, "#B45309", "warranty_claims", "quality", ["PK id | claim_no", "FK supplier_id", "FK contract_id", "failure_date", "claim_status"]),
        _box(1930, 672, 254, 152, "#B45309", "replacement_requests", "quality", ["PK id | request_no", "FK warranty_claim_id", "replacement_receipts", "commercial_links (G02)"]),
    ]
    parts += [
        _arrow("M 316 748 L 366 748", "#0F766E", "arr-teal", 341, 734, "1 : N"),
        _arrow("M 626 748 L 676 748", "#0F766E", "arr-teal", 651, 734, "1 : N"),
        _arrow("M 936 748 L 996 748", "#B45309", "arr-amber", 966, 734, "1 : N"),
        _arrow("M 1256 748 L 1310 748", "#B45309", "arr-amber", 1283, 734, "1 : N"),
        _arrow("M 1884 748 L 1930 748", "#B45309", "arr-amber", 1907, 734, "1 : N"),
        _arrow("M 1084 560 L 1084 606 L 186 606 L 186 672", "#1D4ED8", "arr-blue", 635, 606, "governs", dashed=True),
    ]

    # Band 4: Finance, FX & Credit Recovery
    parts += [
        _box(56, 938, 260, 148, "#BE123C", "invoices", "finance", ["PK id | invoice_no", "FK supplier_le_id", "FK buyer_entity_id", "currency, subtotal", "total_amount, status"]),
        _box(366, 938, 260, 148, "#BE123C", "invoice_lines", "finance", ["PK id | FK invoice_id", "FK po_line_id", "qty, unit_price (C01)", "net_amount, tax_lines"]),
        _box(676, 938, 260, 148, "#BE123C", "payments", "finance", ["PK id | FK invoice_id", "payment_ref", "paid_amount, currency", "paid_at, status"]),
        _box(996, 938, 270, 148, "#BE123C", "fx_rate_sets", "finance", ["PK id | provider", "rate_type, base/quote", "fixing_date, version_no", "rate NUMERIC(18,6) (X11)"], badge="NEW v4"),
        _box(1316, 938, 260, 148, "#BE123C", "fx_calculations", "finance", ["PK id | FK fx_rate_id", "FK invoice_line_id", "source_amount", "converted_amount (E04)"], badge="NEW v4"),
        _box(1626, 938, 266, 148, "#BE123C", "credit_entitlements", "finance", ["PK id | entitlement_no", "FK contract_id, sup_id", "amount_basis, due_date", "status (overdue A01)"]),
        _box(1936, 938, 248, 148, "#BE123C", "credit_recovery_events", "finance", ["PK id | FK entitl_id", "event_type, amount", "event_at, source_ref", "APPEND-ONLY"], badge="AO"),
    ]
    parts += [
        _arrow("M 316 1012 L 366 1012", "#BE123C", "arr-rose", 341, 998, "1 : N"),
        _arrow("M 626 1012 L 676 1012", "#BE123C", "arr-rose", 651, 998, "1 : N"),
        _arrow("M 1266 1012 L 1316 1012", "#BE123C", "arr-rose", 1291, 998, "1 : N"),
        _arrow("M 1892 1012 L 1936 1012", "#BE123C", "arr-rose", 1914, 998, "1 : N"),
        _arrow("M 496 824 L 496 938", "#0F766E", "arr-teal", 496, 874, "bills (1 : N)", dashed=True),
    ]

    # Band 5: Maintenance
    parts += [
        _box(56, 1192, 224, 140, "#7C3AED", "assets", "maintenance", ["PK id | asset_tag", "FK site_id", "asset_class", "criticality"]),
        _box(322, 1192, 224, 140, "#7C3AED", "maintenance_plans", "maintenance", ["PK id | FK asset_id", "plan_type (PM)", "frequency", "plan_tasks"]),
        _box(588, 1192, 224, 140, "#7C3AED", "work_orders", "maintenance", ["PK id | work_order_no", "FK asset_id, site_id", "FK contract_id", "status (S07/M01)"]),
        _box(854, 1192, 218, 140, "#7C3AED", "work_order_task_results", "maintenance", ["PK id | FK wo_id", "result, evidence_ref", "technician", "acceptances"]),
    ]
    parts += [
        _arrow("M 280 1262 L 322 1262", "#7C3AED", "arr-violet", 301, 1248, "1 : N"),
        _arrow("M 546 1262 L 588 1262", "#7C3AED", "arr-violet", 567, 1248, "1 : N"),
        _arrow("M 812 1262 L 854 1262", "#7C3AED", "arr-violet", 833, 1248, "1 : N"),
    ]

    # Band 6: NEW v4 Global Domains (Risk, Trade, Comms)
    parts += [
        _box(1140, 1192, 232, 140, "#DC2626", "screening_subjects", "risk", ["PK id | subject_type", "subject_name", "identifiers (JSONB)", "jurisdiction (E01)"], badge="NEW v4"),
        _box(1410, 1192, 232, 140, "#DC2626", "screening_matches", "risk", ["PK id | FK run_id", "matched_record_ref", "match_score (X10)", "screening_reviews"], badge="NEW v4"),
        _box(1680, 1192, 232, 140, "#0D9488", "tariff_measures", "trade", ["PK id | jurisdiction", "FK classification_id", "origin → destination", "duty_rate (E03)"], badge="NEW v4"),
        _box(1950, 1192, 236, 140, "#0369A1", "communication_threads", "communication", ["PK id | FK supplier_id", "channel_type (email)", "messages, attachments", "ApexMail"]),
    ]
    parts += [
        _arrow("M 1372 1262 L 1410 1262", "#DC2626", "arr-red", 1391, 1248, "1 : N"),
        _arrow("M 1796 1192 L 1796 1118 L 496 1118 L 496 1086", "#0D9488", "arr-teal", 1146, 1118, "trade_assessments → invoice_line (E03)", dashed=True),
    ]

    parts.append("</svg>")
    return "\n".join(parts)


def build_html(tables: list[dict[str, Any]], edges: list[dict[str, str]]) -> str:
    data_json = json.dumps({"tables": tables, "edges": edges, "domains": DOMAIN_META})
    svg_erd = build_svg_erd()
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>SCC v4 — Enterprise ERD &amp; Schema Inspector (13 Domains · {len(tables)} Tables)</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: "Segoe UI", system-ui, Arial, sans-serif; background: #e2e8f0; color: #0f172a; }}
  header {{ background: #0f2744; color: #fff; padding: 12px 20px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; position: sticky; top: 0; z-index: 30; }}
  header h1 {{ margin: 0; font-size: 17px; }}
  .sub {{ font-size: 12px; color: #cbd5e1; }}
  .tab-bar {{ display: flex; gap: 8px; align-items: center; }}
  .pill {{ border: 1px solid #cbd5e1; background: #f8fafc; color: #334155; padding: 5px 12px; border-radius: 999px; font-size: 12px; cursor: pointer; font-weight: 700; text-decoration: none; }}
  .pill.active {{ background: #0284c7; color: #fff; border-color: #0284c7; }}
  .layout {{ display: grid; grid-template-columns: 1fr 370px; min-height: calc(100vh - 58px); }}
  .layout.no-drawer {{ grid-template-columns: 1fr; }}
  .svg-wrap {{ padding: 16px; overflow: auto; display: flex; justify-content: center; }}
  .svg-wrap svg {{ max-width: 100%; height: auto; border-radius: 10px; box-shadow: 0 10px 30px rgba(15,23,42,.14); background: #f8fafc; }}
  .toolbar {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 10px 20px; background: #fff; border-bottom: 1px solid #e2e8f0; }}
  .toolbar input {{ padding: 6px 10px; border: 1px solid #cbd5e1; border-radius: 6px; min-width: 240px; font-size: 13px; }}
  .grid-wrap {{ padding: 16px 20px 40px; background: #f1f5f9; }}
  .band {{ margin-bottom: 18px; background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px; }}
  .band-title {{ font-size: 12px; font-weight: 800; color: #334155; margin-bottom: 10px; text-transform: uppercase; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 10px; }}
  .tbl-card {{ border: 1.5px solid #cbd5e1; border-radius: 8px; overflow: hidden; cursor: pointer; background: #fff; }}
  .tbl-card:hover {{ box-shadow: 0 4px 12px rgba(15,23,42,.1); }}
  .tbl-head {{ padding: 6px 9px; color: #fff; font-size: 12px; font-weight: 700; font-family: ui-monospace, monospace; }}
  .tbl-body {{ padding: 6px 9px; font-size: 11px; color: #475569; display: flex; justify-content: space-between; }}
  aside {{ background: #fff; border-left: 1px solid #e2e8f0; padding: 16px; position: sticky; top: 58px; height: calc(100vh - 58px); overflow-y: auto; }}
  aside h2 {{ margin: 0 0 6px; font-size: 14px; font-family: ui-monospace, monospace; word-break: break-all; }}
  table.cols {{ width: 100%; border-collapse: collapse; font-size: 11.5px; margin-bottom: 14px; }}
  table.cols th {{ text-align: left; border-bottom: 1px solid #cbd5e1; padding: 4px; color: #475569; font-size: 10px; }}
  table.cols td {{ border-bottom: 1px solid #f1f5f9; padding: 4px; font-family: ui-monospace, monospace; }}
  .rel-item {{ padding: 5px 8px; border: 1px solid #e2e8f0; border-radius: 6px; font-size: 11px; font-family: ui-monospace, monospace; cursor: pointer; background: #f8fafc; margin-bottom: 4px; }}
  .rel-item:hover {{ background: #eff6ff; border-color: #93c5fd; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>SCC v4 — Enterprise ERD &amp; Schema Inspector</h1>
    <div class="sub">13 source-side schemas · {len(tables)} tables · {len(edges)} FK edges · Includes Risk, Trade/Tariffs, Multi-Currency FX, Hybrid Lines &amp; Amendments</div>
  </div>
  <div class="tab-bar">
    <button class="pill active" id="tab-diagram" onclick="setView('diagram')">Visual SVG Diagram</button>
    <button class="pill" id="tab-grid" onclick="setView('grid')">All {len(tables)} Tables Inspector</button>
    <a class="pill" style="background:#1e3a5f;color:#fff;border-color:#334155;" href="/">← Control Center</a>
  </div>
</header>
<div class="layout no-drawer" id="layout">
  <div id="view-diagram" class="svg-wrap">{svg_erd}</div>
  <div id="view-grid" style="display:none;">
    <div class="toolbar">
      <input id="search" type="search" placeholder="Search table or column (e.g. risk, tariff, fx, contract)..." />
      <div id="domain-pills" style="display:flex;flex-wrap:wrap;gap:6px;"></div>
    </div>
    <div id="grid-canvas" class="grid-wrap"></div>
  </div>
  <aside id="drawer" style="display:none;"></aside>
</div>
<script>
const DATA = {data_json};
const byId = new Map(DATA.tables.map(t => [t.id, t]));
const outgoing = new Map();
const incoming = new Map();
for (const e of DATA.edges) {{
  if (!outgoing.has(e.from)) outgoing.set(e.from, []);
  outgoing.get(e.from).push(e);
  if (!incoming.has(e.to)) incoming.set(e.to, []);
  incoming.get(e.to).push(e);
}}
let activeDomain = "ALL";
let searchTerm = "";

function setView(mode) {{
  document.getElementById("view-diagram").style.display = mode === "diagram" ? "flex" : "none";
  document.getElementById("view-grid").style.display = mode === "grid" ? "block" : "none";
  document.getElementById("tab-diagram").classList.toggle("active", mode === "diagram");
  document.getElementById("tab-grid").classList.toggle("active", mode === "grid");
  if (mode === "grid") renderGrid();
}}

function clearDrawer() {{
  document.getElementById("drawer").style.display = "none";
  document.getElementById("layout").classList.add("no-drawer");
}}

function selectTable(id) {{
  const t = byId.get(id);
  if (!t) return;
  const drawer = document.getElementById("drawer");
  document.getElementById("layout").classList.remove("no-drawer");
  drawer.style.display = "block";
  const out = outgoing.get(id) || [];
  const inc = incoming.get(id) || [];
  drawer.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:start;">
      <h2>${{t.id}}</h2>
      <button class="pill" onclick="clearDrawer()">✕</button>
    </div>
    <div style="font-size:11px;color:#475569;margin-bottom:10px;">
      ${{t.rls ? "RLS ENABLE+FORCE · " : ""}}${{t.appendOnly ? "APPEND-ONLY · " : ""}}${{t.columns.length}} columns
    </div>
    <table class="cols">
      <thead><tr><th>Column</th><th>Type</th><th>Key</th></tr></thead>
      <tbody>${{t.columns.map(c => `<tr><td>${{c.name}}</td><td>${{c.type}}</td><td>${{c.pk ? "PK" : (c.notNull ? "NN" : "")}}</td></tr>`).join("")}}</tbody>
    </table>
    <div style="font-size:11px;font-weight:700;color:#475569;margin:8px 0 4px;">OUTGOING FKs (${{out.length}})</div>
    ${{out.length ? out.map(e => `<div class="rel-item" onclick="selectTable('${{e.to}}')">→ <strong>${{e.to}}</strong> (${{e.cols}})</div>`).join("") : '<div style="font-size:11px;color:#94a3b8">None</div>'}}
    <div style="font-size:11px;font-weight:700;color:#475569;margin:8px 0 4px;">REFERENCED BY (${{inc.length}})</div>
    ${{inc.length ? inc.map(e => `<div class="rel-item" onclick="selectTable('${{e.from}}')">← <strong>${{e.from}}</strong> (${{e.cols}})</div>`).join("") : '<div style="font-size:11px;color:#94a3b8">None</div>'}}
  `;
}}

document.querySelectorAll(".svg-node").forEach(el => {{
  el.addEventListener("click", () => selectTable(el.getAttribute("data-id")));
}});

function initPills() {{
  const c = document.getElementById("domain-pills");
  c.innerHTML = "";
  for (const d of ["ALL", ...Object.keys(DATA.domains)]) {{
    const btn = document.createElement("button");
    btn.className = "pill" + (activeDomain === d ? " active" : "");
    const cnt = d === "ALL" ? DATA.tables.length : DATA.tables.filter(t => t.schema === d).length;
    btn.textContent = `${{d}} (${{cnt}})`;
    btn.onclick = () => {{ activeDomain = d; initPills(); renderGrid(); }};
    c.appendChild(btn);
  }}
}}

function renderGrid() {{
  const canvas = document.getElementById("grid-canvas");
  canvas.innerHTML = "";
  const q = searchTerm.toLowerCase();
  const schemas = Object.keys(DATA.domains).filter(sc => activeDomain === "ALL" || sc === activeDomain);
  for (const sc of schemas) {{
    const list = DATA.tables.filter(t => t.schema === sc && (!q || t.id.toLowerCase().includes(q) || t.columns.some(c => c.name.toLowerCase().includes(q))));
    if (!list.length) continue;
    const sec = document.createElement("section");
    sec.className = "band";
    sec.innerHTML = `<div class="band-title">${{sc}} (${{list.length}})</div>`;
    const cards = document.createElement("div");
    cards.className = "cards";
    for (const t of list) {{
      const card = document.createElement("div");
      card.className = "tbl-card";
      card.innerHTML = `<div class="tbl-head" style="background:${{t.color}}">${{t.name}}</div><div class="tbl-body"><span>${{t.columns.length}} cols</span><span>→${{(outgoing.get(t.id)||[]).length}} · ←${{(incoming.get(t.id)||[]).length}}</span></div>`;
      card.onclick = () => selectTable(t.id);
      cards.appendChild(card);
    }}
    sec.appendChild(cards);
    canvas.appendChild(sec);
  }}
}}

document.getElementById("search").addEventListener("input", e => {{ searchTerm = e.target.value.trim(); renderGrid(); }});
initPills();
</script>
</body>
</html>
"""


def main() -> None:
    tables, edges = parse_sql_schema()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(build_html(tables, edges), encoding="utf-8")
    print(f"Generated visual SVG ERD -> {OUT_PATH}: {len(tables)} tables, {len(edges)} FK edges")


if __name__ == "__main__":
    main()
