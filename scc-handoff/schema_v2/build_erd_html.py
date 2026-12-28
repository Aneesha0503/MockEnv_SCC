"""Generate an interactive self-contained HTML ERD from scc-handoff/schema_v2/*.sql."""

from __future__ import annotations

import json
import re
from pathlib import Path

SCHEMA_DIR = Path(__file__).resolve().parent
OUT_FILE = SCHEMA_DIR / "KAW_Schema_v2_ERD.html"

SCHEMA_META = {
    "mdm":       {"label": "MDM (Master Data)", "desc": "Companies, plants, storage locations, cost centers, items, UOM & GST tax codes", "color": "#475569", "bg": "#F1F5F9", "border": "#CBD5E1"},
    "pp":        {"label": "PP (Planning)", "desc": "Production Planning: MPS -> BOM (MAKE/BUY) -> MRP -> Production Orders", "color": "#0284C7", "bg": "#E0F2FE", "border": "#7DD3FC"},
    "clm":       {"label": "CLM & SOW", "desc": "Master agreements, versioned contracts, price lines, and Statements of Work", "color": "#2563EB", "bg": "#EFF6FF", "border": "#BFDBFE"},
    "erp":       {"label": "ERP (MM / AP)", "desc": "Suppliers, AVL, PR/PO, GRN header/line, SES, multi-PO invoices, payments, claims & credits", "color": "#0F766E", "bg": "#F0FDFA", "border": "#99F6E4"},
    "qms":       {"label": "QMS (Quality)", "desc": "Inspection lots, dimensional measurements, NCR, replacement/RTV requests", "color": "#B45309", "bg": "#FFFBEB", "border": "#FCD34D"},
    "eam":       {"label": "EAM (CMMS)", "desc": "Functional locations, asset hierarchy, work orders, completions & downtime", "color": "#7C3AED", "bg": "#F5F3FF", "border": "#DDD6FE"},
    "wfm":       {"label": "WFM (Workforce)", "desc": "Contractor resources, assignments, gate clock-in/out time entries & approvals", "color": "#9333EA", "bg": "#FAF5FF", "border": "#E9D5FF"},
    "dms":       {"label": "DMS (Docs)", "desc": "Immutable versioned documents, polymorphic links, emails & attachments", "color": "#0369A1", "bg": "#F0F9FF", "border": "#BAE6FD"},
    "control":   {"label": "Control (Mock)", "desc": "Isolated simulation runs, events, source change cursor & private contract facts", "color": "#BE123C", "bg": "#FFF1F2", "border": "#FECDD3"},
}


def strip_sql_comments(sql: str) -> str:
    return re.sub(r"--[^\n]*", "", sql)


def split_top_level(body: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    in_str = False
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "'" and (i == 0 or body[i - 1] != "\\"):
            in_str = not in_str
        elif not in_str:
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == "," and depth == 0:
                part = "".join(buf).strip()
                if part:
                    parts.append(part)
                buf = []
                i += 1
                continue
        buf.append(ch)
        i += 1
    last = "".join(buf).strip()
    if last:
        parts.append(last)
    return parts


def parse_sql_files() -> dict:
    tables: dict[str, dict] = {}
    fks: list[dict] = []

    sql_files = sorted(SCHEMA_DIR.glob("*.sql"))
    for sql_file in sql_files:
        text = strip_sql_comments(sql_file.read_text(encoding="utf-8"))

        # CREATE TABLE blocks
        idx = 0
        for m in re.finditer(r"CREATE\s+TABLE\s+([a-z_]+)\.([a-z_]+)\s*\(", text, flags=re.IGNORECASE):
            schema, name = m.group(1).lower(), m.group(2).lower()
            start = m.end()
            depth = 1
            pos = start
            while pos < len(text) and depth > 0:
                if text[pos] == "(":
                    depth += 1
                elif text[pos] == ")":
                    depth -= 1
                pos += 1
            body = text[start : pos - 1]
            full_name = f"{schema}.{name}"
            cols = []
            pk_cols: list[str] = []
            unique_groups: list[list[str]] = []
            checks: list[str] = []

            for raw in split_top_level(body):
                item = " ".join(raw.split())
                upper = item.upper()
                if upper.startswith("PRIMARY KEY"):
                    cm = re.search(r"\(([^)]+)\)", item)
                    if cm:
                        pk_cols.extend([c.strip() for c in cm.group(1).split(",")])
                    continue
                if upper.startswith("UNIQUE"):
                    cm = re.search(r"\(([^)]+)\)", item)
                    if cm:
                        unique_groups.append([c.strip() for c in cm.group(1).split(",")])
                    continue
                if upper.startswith("CHECK"):
                    checks.append(item)
                    continue
                if upper.startswith("CONSTRAINT") or upper.startswith("FOREIGN KEY"):
                    continue

                cm = re.match(r"^([a-z_][a-z0-9_]*)\s+(.+)$", item, flags=re.IGNORECASE)
                if not cm:
                    continue
                col_name = cm.group(1).lower()
                rest = cm.group(2)

                # Extract data type (first token possibly with precision)
                tm = re.match(r"^([a-z]+(?:\s*\([^)]+\))?)", rest, flags=re.IGNORECASE)
                col_type = tm.group(1).lower() if tm else rest.split()[0].lower()

                is_pk = bool(re.search(r"\bPRIMARY\s+KEY\b", rest, flags=re.IGNORECASE))
                is_uq = bool(re.search(r"\bUNIQUE\b", rest, flags=re.IGNORECASE))
                is_nn = bool(re.search(r"\bNOT\s+NULL\b", rest, flags=re.IGNORECASE)) or is_pk
                if is_pk and col_name not in pk_cols:
                    pk_cols.append(col_name)

                ref_target = None
                rm = re.search(r"\bREFERENCES\s+([a-z_]+\.[a-z_]+)\s*\(([a-z_]+)\)", rest, flags=re.IGNORECASE)
                if rm:
                    ref_target = rm.group(1).lower()
                    ref_col = rm.group(2).lower()
                    fks.append({
                        "from_table": full_name,
                        "from_col": col_name,
                        "to_table": ref_target,
                        "to_col": ref_col,
                        "nullable": not is_nn,
                    })

                cols.append({
                    "name": col_name,
                    "type": col_type,
                    "pk": is_pk,
                    "uq": is_uq,
                    "nn": is_nn,
                    "fk": ref_target,
                })

            for c in cols:
                if c["name"] in pk_cols:
                    c["pk"] = True
                    c["nn"] = True

            tables[full_name] = {
                "id": full_name,
                "schema": schema,
                "name": name,
                "file": sql_file.name,
                "columns": cols,
                "pk": pk_cols,
                "unique_groups": unique_groups,
                "checks_count": len(checks),
            }

        # ALTER TABLE ... ADD COLUMN ... REFERENCES ...
        for am in re.finditer(
            r"ALTER\s+TABLE\s+([a-z_]+)\.([a-z_]+)\s+ADD\s+COLUMN\s+([a-z_]+)\s+([a-z]+(?:\s*\([^)]+\))?)([^;]*);",
            text,
            flags=re.IGNORECASE,
        ):
            full_name = f"{am.group(1).lower()}.{am.group(2).lower()}"
            col_name = am.group(3).lower()
            col_type = am.group(4).lower()
            rest = am.group(5)
            is_nn = bool(re.search(r"\bNOT\s+NULL\b", rest, flags=re.IGNORECASE))
            ref_target = None
            rm = re.search(r"\bREFERENCES\s+([a-z_]+\.[a-z_]+)\s*\(([a-z_]+)\)", rest, flags=re.IGNORECASE)
            if rm:
                ref_target = rm.group(1).lower()
                fks.append({
                    "from_table": full_name,
                    "from_col": col_name,
                    "to_table": ref_target,
                    "to_col": rm.group(2).lower(),
                    "nullable": not is_nn,
                })
            if full_name in tables:
                tables[full_name]["columns"].append({
                    "name": col_name,
                    "type": col_type,
                    "pk": False,
                    "uq": False,
                    "nn": is_nn,
                    "fk": ref_target,
                })

    return {
        "schemas": SCHEMA_META,
        "tables": list(tables.values()),
        "fks": fks,
    }


HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kaveri Auto Works — Schema v2 Interactive ERD</title>
<style>
  :root {
    --navy: #0f2744;
    --navy2: #1e3a5f;
    --bg: #f1f5f9;
    --card: #ffffff;
    --border: #cbd5e1;
    --text: #0f172a;
    --muted: #64748b;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    background: var(--bg);
    color: var(--text);
    display: flex;
    flex-direction: column;
    height: 100vh;
    overflow: hidden;
  }
  header {
    background: var(--navy);
    color: #fff;
    padding: 12px 20px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    flex-shrink: 0;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.25);
  }
  header h1 { margin: 0; font-size: 18px; font-weight: 700; letter-spacing: -0.01em; }
  header p { margin: 2px 0 0; font-size: 12px; color: #cbd5e1; }
  .stats {
    display: flex;
    gap: 10px;
    align-items: center;
    flex-wrap: wrap;
  }
  .stat-pill {
    background: var(--navy2);
    color: #e2e8f0;
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12px;
    font-weight: 600;
  }
  nav.tabs {
    background: #ffffff;
    border-bottom: 1px solid var(--border);
    padding: 6px 16px;
    display: flex;
    align-items: center;
    gap: 6px;
    overflow-x: auto;
    flex-shrink: 0;
  }
  .tab-btn {
    border: 1px solid transparent;
    background: transparent;
    color: #334155;
    padding: 6px 12px;
    border-radius: 6px;
    font-size: 12.5px;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    transition: all 0.12s;
  }
  .tab-btn:hover { background: #f1f5f9; }
  .tab-btn.active {
    background: var(--navy);
    color: #fff;
  }
  .dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
  }
  .toolbar-spacer { flex: 1; }
  .search-box {
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 5px 10px;
    font-size: 12.5px;
    width: 210px;
    outline: none;
  }
  .search-box:focus { border-color: #2563eb; box-shadow: 0 0 0 2px rgba(37,99,235,.15); }
  .ctrl-btn {
    border: 1px solid var(--border);
    background: #fff;
    color: #334155;
    border-radius: 6px;
    padding: 4px 9px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }
  .ctrl-btn:hover { background: #f8fafc; }

  main {
    flex: 1;
    display: flex;
    overflow: hidden;
    position: relative;
  }
  #canvas-wrap {
    flex: 1;
    overflow: auto;
    position: relative;
    background:
      radial-gradient(#cbd5e1 1px, transparent 1px);
    background-size: 20px 20px;
    background-color: #f8fafc;
  }
  #diagram-stage {
    position: relative;
    transform-origin: 0 0;
    padding: 32px 128px 60px;
  }
  .map-panel {
    background: #fff;
    border: 1.5px solid #cbd5e1;
    border-radius: 12px;
    padding: 20px 24px;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.06);
    max-width: 1120px;
  }
  .map-panel h2 { margin: 0 0 6px; font-size: 17px; color: #0f2744; }
  .map-panel p { margin: 0 0 14px; font-size: 13px; color: #475569; }
  .map-table { width: 100%; border-collapse: collapse; font-size: 13px; margin-bottom: 16px; }
  .map-table th {
    background: #0f2744; color: #fff; text-align: left; padding: 10px 12px;
    font-weight: 700; font-size: 12px; letter-spacing: 0.02em;
  }
  .map-table td { padding: 10px 12px; border-bottom: 1px solid #e2e8f0; color: #0f172a; }
  .map-table tr:nth-child(even) td { background: #f8fafc; }
  .map-table code { background: #eff6ff; color: #1d4ed8; padding: 2px 6px; border-radius: 4px; font-size: 12px; }
  .sql-box {
    background: #0f172a; color: #e2e8f0; padding: 14px 16px; border-radius: 8px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px;
    overflow-x: auto; line-height: 1.5; margin: 0;
  }
  svg#fk-layer {
    position: absolute;
    inset: 0;
    z-index: 1;
    pointer-events: none;
    overflow: visible;
  }
  svg#fk-layer path.fk-line { pointer-events: stroke; cursor: pointer; transition: stroke-width 0.1s, stroke-opacity 0.1s; }
  svg#fk-layer path.fk-line:hover { stroke-width: 3.4 !important; stroke-opacity: 1 !important; }
  .lane {
    border: 1.5px solid var(--border);
    border-radius: 12px;
    padding: 16px 18px 22px;
    margin-bottom: 34px;
    position: relative;
  }
  .lane-title {
    font-size: 11.5px;
    font-weight: 800;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-bottom: 14px;
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .lane-grid {
    display: flex;
    flex-wrap: wrap;
    gap: 24px 26px;
    align-items: flex-start;
  }
  .tbl-card {
    background: #fff;
    border: 1.5px solid #cbd5e1;
    border-radius: 8px;
    min-width: 220px;
    max-width: 280px;
    box-shadow: 0 2px 5px rgba(15, 23, 42, 0.06);
    cursor: pointer;
    position: relative;
    z-index: 2;
    transition: transform 0.1s, box-shadow 0.1s, opacity 0.15s, border-color 0.15s;
  }
  .tbl-card.compact { min-width: 180px; max-width: 220px; }
  .tbl-card:hover {
    box-shadow: 0 6px 16px rgba(15, 23, 42, 0.14);
    transform: translateY(-1px);
  }
  .tbl-card.dimmed { opacity: 0.22; }
  .tbl-card.selected {
    border-color: #0f172a;
    box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.35), 0 8px 20px rgba(15,23,42,.18);
    z-index: 5;
  }
  .tbl-card.related {
    box-shadow: 0 0 0 2px rgba(15, 23, 42, 0.25), 0 4px 12px rgba(15,23,42,.12);
    z-index: 4;
  }
  .tbl-hdr {
    padding: 7px 10px;
    border-radius: 6px 6px 0 0;
    color: #fff;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .tbl-name { font-size: 12.5px; font-weight: 700; word-break: break-all; }
  .tbl-schema { font-size: 10px; opacity: 0.85; font-weight: 600; text-transform: uppercase; }
  .tbl-cols { padding: 4px 0; font-size: 11px; }
  .col-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 2px 10px;
    border-bottom: 1px solid #f1f5f9;
  }
  .col-row:last-child { border-bottom: none; }
  .col-left { display: flex; align-items: center; gap: 4px; overflow: hidden; }
  .col-n { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; color: #0f172a; white-space: nowrap; }
  .col-t { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; color: #64748b; font-size: 10px; white-space: nowrap; }
  .badge {
    font-size: 9px;
    font-weight: 800;
    padding: 1px 4px;
    border-radius: 3px;
    flex-shrink: 0;
  }
  .b-pk { background: #fef3c7; color: #92400e; border: 1px solid #fcd34d; }
  .b-fk { background: #dbeafe; color: #1e40af; border: 1px solid #93c5fd; }
  .b-uq { background: #dcfce7; color: #166534; border: 1px solid #86efac; }
  .compact-summary {
    padding: 6px 10px;
    font-size: 11px;
    color: #475569;
    display: flex;
    justify-content: space-between;
  }

  aside#inspector {
    position: absolute;
    top: 0;
    right: 0;
    bottom: 0;
    width: 340px;
    background: #fff;
    border-left: 1px solid var(--border);
    box-shadow: -6px 0 24px rgba(15, 23, 42, 0.14);
    display: flex;
    flex-direction: column;
    overflow: hidden;
    z-index: 20;
  }
  aside#inspector.hidden { display: none; }
  aside#inspector.collapsed { display: none; }
  #insp-expand-btn {
    position: absolute;
    top: 14px;
    right: 12px;
    z-index: 21;
    background: var(--navy);
    color: #fff;
    border: none;
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    box-shadow: 0 3px 10px rgba(15, 23, 42, 0.2);
  }
  #insp-expand-btn:hover { background: var(--navy2); }
  #insp-expand-btn.hidden { display: none; }
  .insp-hdr {
    padding: 12px 14px;
    border-bottom: 1px solid var(--border);
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 8px;
  }
  .insp-hdr-actions { display: flex; gap: 4px; flex-shrink: 0; }
  .insp-hdr h2 { margin: 0; font-size: 14px; word-break: break-all; }
  .insp-sub { font-size: 11.5px; color: var(--muted); margin-top: 2px; }
  .insp-body {
    flex: 1;
    overflow-y: auto;
    padding: 12px 14px;
    font-size: 12px;
  }
  .insp-sec { margin-bottom: 16px; }
  .insp-sec h3 {
    margin: 0 0 6px;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #475569;
    border-bottom: 1px solid #e2e8f0;
    padding-bottom: 4px;
  }
  .insp-col {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 4px 0;
    border-bottom: 1px dashed #e2e8f0;
    gap: 6px;
  }
  .fk-chip {
    display: block;
    padding: 5px 8px;
    margin: 4px 0;
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    cursor: pointer;
    font-size: 11.5px;
    color: #1e293b;
  }
  .fk-chip:hover { background: #eff6ff; border-color: #93c5fd; }
  .fk-chip code { color: #1d4ed8; font-weight: 600; }
  .hint-bar {
    background: #fff;
    border-top: 1px solid var(--border);
    padding: 5px 16px;
    font-size: 11.5px;
    color: #64748b;
    display: flex;
    justify-content: space-between;
    flex-shrink: 0;
  }
</style>
</head>
<body>

<header>
  <div>
    <h1>Kaveri Auto Works — Database Schema</h1>
  </div>
  <div class="stats" id="header-stats"></div>
</header>

<nav class="tabs" id="tabs-bar">
  <button class="tab-btn active" data-view="overview">Full System Map</button>
  <button class="tab-btn" data-view="flow-pp">PP → PR → PO Flow</button>
  <button class="tab-btn" data-view="flow-p2p">Goods P2P &amp; QMS</button>
  <button class="tab-btn" data-view="flow-svc">Services (SOW → SES)</button>
  <button class="tab-btn" data-view="part-map">Operational Mappings</button>
  <span style="width:1px;height:20px;background:#cbd5e1;margin:0 4px;"></span>
  <div id="schema-tabs" style="display:flex;gap:4px;"></div>
  <span class="toolbar-spacer"></span>
  <input id="search" class="search-box" type="search" placeholder="Search table or column…">
  <button class="ctrl-btn" id="btn-lines" title="Cycle FK lines: Selected / All / Off">Lines: Selected</button>
  <button class="ctrl-btn" id="btn-zoom-out" title="Zoom out">−</button>
  <span id="zoom-label" style="font-size:11.5px;color:#475569;min-width:38px;text-align:center;">100%</span>
  <button class="ctrl-btn" id="btn-zoom-in" title="Zoom in">+</button>
  <button class="ctrl-btn" id="btn-zoom-reset" title="Reset zoom">Reset</button>
</nav>

<main>
  <div id="canvas-wrap">
    <div id="diagram-stage">
      <svg id="fk-layer"></svg>
      <div id="content"></div>
    </div>
  </div>
  <button id="insp-expand-btn" class="hidden" title="Expand table inspector">« Inspector</button>
  <aside id="inspector" class="hidden">
    <div class="insp-hdr">
      <div>
        <h2 id="insp-title">Select a table</h2>
        <div class="insp-sub" id="insp-sub"></div>
      </div>
      <div class="insp-hdr-actions">
        <button class="ctrl-btn" id="btn-collapse-insp" title="Collapse sidebar to view tables underneath">»</button>
        <button class="ctrl-btn" id="btn-close-insp" title="Close &amp; clear selection">✕</button>
      </div>
    </div>
    <div class="insp-body" id="insp-body"></div>
  </aside>
</main>

<div class="hint-bar">
  <span>Click any table card to highlight incoming &amp; outgoing foreign keys and inspect all columns.</span>
  <span id="status-right"></span>
</div>

<script>
const DATA = __DATA_JSON__;

const TABLE_MAP = new Map(DATA.tables.map(t => [t.id, t]));
let currentView = "overview";
let selectedTable = null;
let lineMode = "selected"; // 'selected' | 'all' | 'off'
let zoom = 1;
let searchQuery = "";

const OVERVIEW_LANES = [
  {
    title: "1. Foundation — Master Data & Governing Contracts (mdm + clm)",
    color: "#2563EB", bg: "#EFF6FF", border: "#BFDBFE",
    tables: [
      "mdm.companies", "mdm.plants", "mdm.storage_locations",
      "mdm.cost_centers", "mdm.items", "mdm.uom_conversions",
      "mdm.tax_codes", "mdm.product_variants",
      "clm.contracts", "clm.contract_versions",
      "clm.contract_lines", "clm.statements_of_work", "clm.sow_lines",
      "clm.contract_status_history"
    ]
  },
  {
    title: "2. Production Planning (pp) — MPS → BOM (MAKE / BUY) → MRP → Production Orders & Variants",
    color: "#0284C7", bg: "#E0F2FE", border: "#7DD3FC",
    tables: [
      "pp.production_plans", "pp.bom_headers", "pp.bom_lines",
      "pp.mrp_runs", "pp.mrp_requirements", "pp.production_orders",
      "pp.part_sourcing_map"
    ]
  },
  {
    title: "3. Suppliers, Sourcing (AVL), Requisitions & Purchase Orders (erp)",
    color: "#0F766E", bg: "#F0FDFA", border: "#99F6E4",
    tables: [
      "erp.suppliers", "erp.supplier_sites", "erp.supplier_scorecards",
      "erp.approved_suppliers", "erp.purchase_requisitions", "erp.pr_lines",
      "erp.purchase_orders", "erp.po_lines"
    ]
  },
  {
    title: "4. Receiving (GRN) & Quality Management (erp + qms)",
    color: "#B45309", bg: "#FFFBEB", border: "#FCD34D",
    tables: [
      "erp.goods_receipts", "erp.goods_receipt_lines",
      "qms.inspections", "qms.inspection_measurements",
      "qms.non_conformance_reports", "qms.replacement_requests", "qms.replacement_receipts"
    ]
  },
  {
    title: "5. Maintenance, Contractor Workforce & Service Acceptance (eam + wfm + erp)",
    color: "#7C3AED", bg: "#F5F3FF", border: "#DDD6FE",
    tables: [
      "eam.functional_locations", "eam.assets", "eam.work_orders",
      "eam.completions", "eam.operating_windows", "eam.downtime_events",
      "wfm.resources", "wfm.assignments", "wfm.time_entries", "wfm.time_approvals",
      "erp.service_entries", "erp.service_entry_lines"
    ]
  },
  {
    title: "6. AP Billing, 3-Way Match, Payments & Recovery (erp)",
    color: "#0F766E", bg: "#F8FAFC", border: "#CBD5E1",
    tables: [
      "erp.invoices", "erp.invoice_lines", "erp.invoice_holds",
      "erp.payments", "erp.payment_applications",
      "erp.claims", "erp.settlement_agreements",
      "erp.credit_notes", "erp.credit_note_lines", "erp.credit_applications"
    ]
  },
  {
    title: "7. Documents (dms) & Isolated Simulation Control (control)",
    color: "#BE123C", bg: "#FFF1F2", border: "#FECDD3",
    tables: [
      "dms.documents", "dms.document_links", "dms.emails", "dms.email_attachments",
      "control.config_versions", "control.template_versions", "control.runs",
      "control.contract_facts", "control.source_changes", "control.events",
      "control.event_actions", "control.event_links"
    ]
  }
];

const FLOW_VIEWS = {
  "flow-pp": [
    {
      title: "Demand, Variants & BOM (pp + mdm)",
      color: "#0284C7", bg: "#E0F2FE", border: "#7DD3FC",
      tables: ["mdm.plants", "mdm.items", "mdm.product_variants", "pp.part_sourcing_map", "pp.production_plans", "pp.bom_headers", "pp.bom_lines"]
    },
    {
      title: "MRP Explosion & Make vs. Buy Split",
      color: "#0284C7", bg: "#F0F9FF", border: "#BAE6FD",
      tables: ["pp.mrp_runs", "pp.mrp_requirements", "pp.production_orders"]
    },
    {
      title: "Sourcing (AVL / Scorecards) → Purchase Requisition → Purchase Order",
      color: "#0F766E", bg: "#F0FDFA", border: "#99F6E4",
      tables: ["erp.suppliers", "erp.supplier_scorecards", "erp.approved_suppliers", "erp.purchase_requisitions", "erp.pr_lines", "erp.purchase_orders", "erp.po_lines"]
    }
  ],
  "flow-p2p": [
    {
      title: "Contract & Order (clm + erp)",
      color: "#2563EB", bg: "#EFF6FF", border: "#BFDBFE",
      tables: ["clm.contracts", "clm.contract_versions", "clm.contract_lines", "erp.purchase_orders", "erp.po_lines"]
    },
    {
      title: "Goods Receipt (GRN Header/Line) & Quality (Inspections, NCR, RTV)",
      color: "#B45309", bg: "#FFFBEB", border: "#FCD34D",
      tables: ["erp.goods_receipts", "erp.goods_receipt_lines", "qms.inspections", "qms.inspection_measurements", "qms.non_conformance_reports", "qms.replacement_requests", "qms.replacement_receipts"]
    },
    {
      title: "3-Way Match Invoice, Holds, Payments & Quality Claims",
      color: "#0F766E", bg: "#F0FDFA", border: "#99F6E4",
      tables: ["erp.invoices", "erp.invoice_lines", "erp.invoice_holds", "erp.payments", "erp.payment_applications", "erp.claims", "erp.settlement_agreements", "erp.credit_notes", "erp.credit_note_lines", "erp.credit_applications"]
    }
  ],
  "flow-svc": [
    {
      title: "MSA & Statement of Work (clm)",
      color: "#2563EB", bg: "#EFF6FF", border: "#BFDBFE",
      tables: ["clm.contracts", "clm.contract_versions", "clm.statements_of_work", "clm.sow_lines"]
    },
    {
      title: "Service PR / PO & Plant Maintenance Execution (erp + eam)",
      color: "#7C3AED", bg: "#F5F3FF", border: "#DDD6FE",
      tables: ["erp.purchase_requisitions", "erp.pr_lines", "erp.purchase_orders", "erp.po_lines", "eam.functional_locations", "eam.assets", "eam.work_orders", "eam.completions", "eam.downtime_events"]
    },
    {
      title: "Contractor Timekeeping (wfm) → Service Entry Sheet (erp) → Invoice",
      color: "#9333EA", bg: "#FAF5FF", border: "#E9D5FF",
      tables: ["wfm.resources", "wfm.assignments", "wfm.time_entries", "wfm.time_approvals", "erp.service_entries", "erp.service_entry_lines", "erp.invoices", "erp.invoice_lines"]
    }
  ]
};

function init() {
  const businessCount = DATA.tables.filter(t => t.schema !== "control").length;
  document.getElementById("header-stats").innerHTML = `
    <span class="stat-pill">9 Schemas</span>
    <span class="stat-pill">${DATA.tables.length} Tables (${businessCount} Business)</span>
    <span class="stat-pill">${DATA.fks.length} Foreign Keys</span>
  `;

  const schemaTabs = document.getElementById("schema-tabs");
  Object.entries(DATA.schemas).forEach(([key, meta]) => {
    const count = DATA.tables.filter(t => t.schema === key).length;
    const btn = document.createElement("button");
    btn.className = "tab-btn";
    btn.dataset.view = `schema:${key}`;
    btn.innerHTML = `<span class="dot" style="background:${meta.color}"></span>${key} (${count})`;
    schemaTabs.appendChild(btn);
  });

  document.querySelectorAll(".tab-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      currentView = btn.dataset.view;
      selectedTable = null;
      document.getElementById("inspector").classList.add("hidden");
      document.getElementById("inspector").classList.remove("collapsed");
      document.getElementById("insp-expand-btn").classList.add("hidden");
      render();
    });
  });

  document.getElementById("search").addEventListener("input", e => {
    searchQuery = e.target.value.trim().toLowerCase();
    applyHighlight();
  });

  document.getElementById("btn-lines").addEventListener("click", e => {
    const order = ["all", "selected", "off"];
    lineMode = order[(order.indexOf(lineMode) + 1) % order.length];
    const labels = { all: "Lines: All", selected: "Lines: Selected", off: "Lines: Off" };
    e.target.textContent = labels[lineMode];
    drawLines();
  });

  document.getElementById("btn-zoom-in").addEventListener("click", () => setZoom(zoom + 0.1));
  document.getElementById("btn-zoom-out").addEventListener("click", () => setZoom(zoom - 0.1));
  document.getElementById("btn-zoom-reset").addEventListener("click", () => setZoom(1));
  document.getElementById("btn-collapse-insp").addEventListener("click", () => {
    document.getElementById("inspector").classList.add("collapsed");
    document.getElementById("insp-expand-btn").classList.remove("hidden");
  });
  document.getElementById("insp-expand-btn").addEventListener("click", () => {
    document.getElementById("inspector").classList.remove("collapsed");
    document.getElementById("insp-expand-btn").classList.add("hidden");
  });
  document.getElementById("btn-close-insp").addEventListener("click", () => {
    selectedTable = null;
    document.getElementById("inspector").classList.add("hidden");
    document.getElementById("inspector").classList.remove("collapsed");
    document.getElementById("insp-expand-btn").classList.add("hidden");
    applyHighlight();
    drawLines();
  });

  window.addEventListener("resize", () => requestAnimationFrame(drawLines));
  if (typeof ResizeObserver !== "undefined") {
    const ro = new ResizeObserver(() => requestAnimationFrame(drawLines));
    ro.observe(document.getElementById("canvas-wrap"));
    ro.observe(document.getElementById("diagram-stage"));
  }
  render();
}

function setZoom(val) {
  zoom = Math.max(0.4, Math.min(1.6, Math.round(val * 10) / 10));
  document.getElementById("diagram-stage").style.transform = `scale(${zoom})`;
  document.getElementById("zoom-label").textContent = `${Math.round(zoom * 100)}%`;
}

function renderCard(t, compact) {
  const meta = DATA.schemas[t.schema];
  const card = document.createElement("div");
  card.className = "tbl-card" + (compact ? " compact" : "");
  card.dataset.table = t.id;
  card.style.borderColor = meta.border;

  const hdr = document.createElement("div");
  hdr.className = "tbl-hdr";
  hdr.style.background = meta.color;
  hdr.innerHTML = `<span class="tbl-name">${t.name}</span><span class="tbl-schema">${t.schema}</span>`;
  card.appendChild(hdr);

  if (compact) {
    const fkCount = DATA.fks.filter(f => f.from_table === t.id).length;
    const body = document.createElement("div");
    body.className = "compact-summary";
    body.innerHTML = `<span>${t.columns.length} cols</span><span>${fkCount} FK out</span>`;
    card.appendChild(body);
  } else {
    const colsWrap = document.createElement("div");
    colsWrap.className = "tbl-cols";
    t.columns.forEach(c => {
      const row = document.createElement("div");
      row.className = "col-row";
      const badges = [
        c.pk ? `<span class="badge b-pk">PK</span>` : "",
        c.fk ? `<span class="badge b-fk" title="→ ${c.fk}">FK</span>` : "",
        (!c.pk && c.uq) ? `<span class="badge b-uq">UQ</span>` : "",
      ].join("");
      row.innerHTML = `
        <div class="col-left">${badges}<span class="col-n">${c.name}</span></div>
        <span class="col-t">${c.type}</span>
      `;
      colsWrap.appendChild(row);
    });
    card.appendChild(colsWrap);
  }

  card.addEventListener("click", ev => {
    ev.stopPropagation();
    selectTable(t.id);
  });
  return card;
}

function render() {
  const content = document.getElementById("content");
  content.innerHTML = "";
  const compact = currentView === "overview";

  if (currentView === "part-map") {
    document.getElementById("fk-layer").innerHTML = "";
    content.innerHTML = `
      <div class="map-panel" style="max-width:1180px;">
        <h2>1. Part Sourcing Map (<code>pp.part_sourcing_map</code>)</h2>
        <p>Approved component-to-supplier-to-variant mapping table. Referenced by <code>erp.po_lines.part_sourcing_map_id</code> on purchase orders.</p>
        <table class="map-table">
          <thead><tr><th>Column</th><th>Source / Reference</th><th>Description</th></tr></thead>
          <tbody>
            <tr><td><code>id</code> / <code>mapping_code</code></td><td>PK / UNIQUE</td><td>Mapping identifier referenced by <code>erp.po_lines.part_sourcing_map_id</code></td></tr>
            <tr><td><code>component</code></td><td><code>pp.part_sourcing_map.component</code></td><td>Component name aligned with <code>mdm.items.name</code></td></tr>
            <tr><td><code>oem_number</code></td><td><code>mdm.items.oem_number</code></td><td>OEM part number</td></tr>
            <tr><td><code>supplier_id</code></td><td>FK &rarr; <code>erp.suppliers.id</code></td><td>External supplier</td></tr>
            <tr><td><code>supplier_mpn</code></td><td><code>pp.part_sourcing_map.supplier_mpn</code></td><td>Supplier Manufacturer Part Number (also stored on <code>erp.po_lines.supplier_mpn</code>)</td></tr>
            <tr><td><code>plant_gln</code></td><td><code>mdm.plants.plant_gln</code></td><td>Receiving plant GLN</td></tr>
            <tr><td><code>model_variant</code></td><td><code>pp.part_sourcing_map.model_variant</code></td><td>Vehicle model/variant applicability (optional FK <code>variant_id</code> &rarr; <code>mdm.product_variants.id</code>)</td></tr>
            <tr><td><code>effective_from</code> / <code>effective_to</code></td><td>date window</td><td>Validity period</td></tr>
          </tbody>
        </table>

        <h2 style="margin-top:26px;">2. Approved Vendor List (AVL) &amp; Supplier Scorecard</h2>
        <p>Tracks supplier approval status, quota splits, lead times, and quality/delivery metrics per plant and part.</p>
        <table class="map-table">
          <thead><tr><th>Field</th><th>Source Table.Column</th><th>Description</th></tr></thead>
          <tbody>
            <tr><td>Plant &amp; OEM Part</td><td><code>mdm.plants.code</code>, <code>mdm.items.oem_number</code></td><td>Plant and part scope</td></tr>
            <tr><td>Supplier &amp; Qualification</td><td><code>erp.suppliers.name</code>, <code>erp.approved_suppliers.qualification_status</code></td><td><code>APPROVED</code>, <code>CONDITIONAL</code>, or <code>BLOCKED</code></td></tr>
            <tr><td>Quota / Lead Time / MOQ</td><td><code>erp.approved_suppliers.quota_pct</code>, <code>lead_time_days</code>, <code>moq</code></td><td>Allocation split across qualified suppliers</td></tr>
            <tr><td>Quality &amp; Delivery Score</td><td><code>erp.supplier_scorecards.quality_ppm</code>, <code>otd_pct</code>, <code>overall_rating</code></td><td>Defect rate (PPM) and on-time delivery percentage</td></tr>
            <tr><td>Contract Link</td><td><code>erp.approved_suppliers.contract_version_id</code></td><td>Contract version governing pricing and terms</td></tr>
          </tbody>
        </table>

        <h2 style="margin-top:26px;">3. Vehicle Variant &rarr; BOM Explosion (<code>MAKE</code> / <code>BUY</code>)</h2>
        <p>Defines component quantities per finished unit and marks each part as in-house manufactured or purchased.</p>
        <table class="map-table">
          <thead><tr><th>Field</th><th>Source Table.Column</th><th>Description</th></tr></thead>
          <tbody>
            <tr><td>Model / Variant</td><td><code>mdm.product_variants</code></td><td>Platform and powertrain (<code>ICE</code>, <code>EV</code>, <code>HYBRID</code>, <code>CNG</code>, <code>ALL</code>)</td></tr>
            <tr><td>BOM Header</td><td><code>pp.bom_headers.bom_no</code>, <code>revision</code>, <code>parent_item_id</code></td><td>Versioned BOM per plant and variant</td></tr>
            <tr><td>Component &amp; Qty</td><td><code>pp.bom_lines.child_item_id</code>, <code>qty_per_base</code>, <code>scrap_pct</code></td><td>Quantity per unit including scrap allowance</td></tr>
            <tr><td>Make vs. Buy Flag</td><td><code>pp.bom_lines.procurement_type</code></td><td><code>MAKE</code> (production order) or <code>BUY</code> (purchase requisition)</td></tr>
            <tr><td>Issue Location</td><td><code>mdm.storage_locations.code</code></td><td>Line-side or raw-store consumption location</td></tr>
          </tbody>
        </table>

        <h2 style="margin-top:26px;">4. Production Plan (MPS) &rarr; MRP &rarr; PR &rarr; PO</h2>
        <p>Links plant build targets to production orders and supplier purchase orders.</p>
        <table class="map-table">
          <thead><tr><th>Stage</th><th>Key Tables &amp; Columns</th><th>Linkage</th></tr></thead>
          <tbody>
            <tr><td>MPS Plan</td><td><code>pp.production_plans</code> (<code>plan_no</code>, <code>finished_item_id</code>, <code>planned_qty</code>)</td><td>Period build target per plant</td></tr>
            <tr><td>MRP Netting</td><td><code>pp.mrp_runs</code>, <code>pp.mrp_requirements</code> (<code>gross_qty</code>, <code>on_hand_qty</code>, <code>open_po_qty</code>, <code>net_qty</code>)</td><td><code>production_plan_id</code> &rarr; <code>pp.production_plans.id</code></td></tr>
            <tr><td>In-House Build (<code>MAKE</code>)</td><td><code>pp.production_orders</code> (<code>prod_order_no</code>, <code>planned_qty</code>, <code>completed_qty</code>)</td><td><code>mrp_requirement_id</code> &rarr; <code>pp.mrp_requirements.id</code></td></tr>
            <tr><td>Purchase Requisition (<code>BUY</code>)</td><td><code>erp.purchase_requisitions</code>, <code>erp.pr_lines</code> (<code>source_type</code>, <code>needed_by_date</code>)</td><td><code>mrp_requirement_id</code> / <code>work_order_id</code> / <code>sow_line_id</code></td></tr>
            <tr><td>Purchase Order</td><td><code>erp.purchase_orders</code>, <code>erp.po_lines</code> (<code>po_no</code>, <code>unit_price</code>, <code>due_on</code>)</td><td><code>pr_line_id</code> &amp; <code>part_sourcing_map_id</code></td></tr>
          </tbody>
        </table>

        <h2 style="margin-top:26px;">5. Goods 3-Way Match (<code>PO &harr; GRN &harr; Invoice</code>)</h2>
        <p>Line-level reconciliation between ordered commitments, physical receipts, and supplier billing.</p>
        <table class="map-table">
          <thead><tr><th>Document</th><th>Key Tables &amp; Columns</th><th>Linkage</th></tr></thead>
          <tbody>
            <tr><td>Purchase Order</td><td><code>erp.purchase_orders</code>, <code>erp.po_lines</code> (<code>quantity</code>, <code>unit_price</code>, tolerances)</td><td>Committed quantity &amp; contracted price</td></tr>
            <tr><td>Goods Receipt (GRN)</td><td><code>erp.goods_receipts</code>, <code>erp.goods_receipt_lines</code> (<code>grn_no</code>, <code>batch_no</code>, <code>movement_type</code>, <code>stock_status</code>)</td><td><code>po_line_id</code> &rarr; <code>erp.po_lines.id</code></td></tr>
            <tr><td>Supplier Invoice</td><td><code>erp.invoices</code>, <code>erp.invoice_lines</code> (<code>invoice_no</code>, <code>hsn_sac_code</code>, <code>tax_amount</code>, <code>line_total</code>)</td><td><code>po_line_id</code> &amp; <code>receipt_line_id</code></td></tr>
            <tr><td>AP Holds</td><td><code>erp.invoice_holds</code> (<code>hold_type</code>, <code>amount</code>, <code>placed_on</code>, <code>released_on</code>)</td><td><code>invoice_id</code> / <code>invoice_line_id</code></td></tr>
          </tbody>
        </table>

        <h2 style="margin-top:26px;">6. Quality Inspection, NCR &amp; Replacement (RTV) Chain</h2>
        <p>Traceability from incoming lot inspection through non-conformance handling and supplier replacement deliveries.</p>
        <table class="map-table">
          <thead><tr><th>Stage</th><th>Key Tables &amp; Columns</th><th>Linkage</th></tr></thead>
          <tbody>
            <tr><td>Inspection Lot</td><td><code>qms.inspections</code> (<code>inspection_lot_no</code>, <code>sample_quantity</code>, <code>accepted_quantity</code>, <code>rejected_quantity</code>, <code>disposition</code>)</td><td><code>receipt_line_id</code> &rarr; <code>erp.goods_receipt_lines.id</code></td></tr>
            <tr><td>Measurements</td><td><code>qms.inspection_measurements</code> (<code>characteristic_name</code>, <code>spec_min</code>, <code>spec_max</code>, <code>measured_value</code>, <code>result</code>)</td><td><code>inspection_id</code> &rarr; <code>qms.inspections.id</code></td></tr>
            <tr><td>NCR</td><td><code>qms.non_conformance_reports</code> (<code>ncr_no</code>, <code>severity</code>, <code>root_cause</code>, <code>disposition</code>, <code>status</code>)</td><td><code>inspection_id</code>, <code>supplier_id</code>, <code>item_id</code></td></tr>
            <tr><td>Replacement / RTV</td><td><code>qms.replacement_requests</code> (<code>rma_no</code>, <code>requested_quantity</code>), <code>qms.replacement_receipts</code></td><td>Links replacement GRN line back to original rejection</td></tr>
          </tbody>
        </table>

        <h2 style="margin-top:26px;">7. Services: MSA &rarr; SOW &rarr; Service PO &rarr; Work Order &rarr; SES</h2>
        <p>Connects commercial service agreements, operational maintenance execution, contractor timekeeping, and billing acceptance.</p>
        <table class="map-table">
          <thead><tr><th>Stage</th><th>Key Tables &amp; Columns</th><th>Linkage</th></tr></thead>
          <tbody>
            <tr><td>MSA &amp; SOW</td><td><code>clm.contracts</code>, <code>clm.statements_of_work</code> (<code>sow_no</code>, <code>pricing_model</code>, <code>cap_amount</code>), <code>clm.sow_lines</code></td><td>Defines scope, approved roles, rates &amp; milestones</td></tr>
            <tr><td>Service PO</td><td><code>erp.purchase_orders</code> (<code>po_type = 'SERVICE'</code>), <code>erp.po_lines</code></td><td><code>sow_line_id</code> &rarr; <code>clm.sow_lines.id</code></td></tr>
            <tr><td>Work Order &amp; Asset</td><td><code>eam.functional_locations</code>, <code>eam.assets</code>, <code>eam.work_orders</code> (<code>wo_no</code>, <code>wo_type</code>, <code>failure_code</code>), <code>eam.completions</code></td><td><code>sow_id</code> &rarr; <code>clm.statements_of_work.id</code></td></tr>
            <tr><td>Contractor Time</td><td><code>wfm.resources</code>, <code>wfm.assignments</code>, <code>wfm.time_entries</code> (<code>clock_in_at</code>, <code>clock_out_at</code>, <code>time_type</code>, <code>work_kind</code>), <code>wfm.time_approvals</code></td><td><code>work_order_id</code>, <code>po_line_id</code>, <code>sow_line_id</code></td></tr>
            <tr><td>Service Entry Sheet</td><td><code>erp.service_entries</code>, <code>erp.service_entry_lines</code> (<code>ses_no</code>, <code>accepted_quantity</code>, <code>line_amount</code>)</td><td>Referenced by <code>erp.invoice_lines.service_entry_line_id</code></td></tr>
          </tbody>
        </table>

        <h2 style="margin-top:26px;">8. Settlement, Claims &amp; Credit Recovery</h2>
        <p>Separates billed amounts, holds, cash payments (net of TDS), approved claims, issued credit notes, and realized applications.</p>
        <table class="map-table">
          <thead><tr><th>Flow</th><th>Key Tables &amp; Columns</th><th>Operational Meaning</th></tr></thead>
          <tbody>
            <tr><td>Cash Settlement</td><td><code>erp.payments</code> (<code>payment_no</code>, <code>payment_method</code>, <code>bank_reference_utr</code>, <code>gross_amount</code>, <code>tds_withheld_amount</code>, <code>net_amount</code>) &rarr; <code>erp.payment_applications</code></td><td>Tracks actual bank disbursements allocated to invoices</td></tr>
            <tr><td>Claim &amp; Settlement</td><td><code>erp.claims</code> (<code>claim_no</code>, <code>claim_kind</code>, <code>ncr_id</code>, <code>work_order_id</code>, <code>claimed_amount</code>, <code>approved_amount</code>) &rarr; <code>erp.settlement_agreements</code></td><td>Links rebate, warranty, quality, and service claims to agreed recovery</td></tr>
            <tr><td>Credit Realization</td><td><code>erp.credit_notes</code>, <code>erp.credit_note_lines</code> &rarr; <code>erp.credit_applications</code></td><td>Distinguishes issued credit notes from credits applied against invoices</td></tr>
          </tbody>
        </table>
      </div>
    `;
    document.getElementById("status-right").textContent = "Showing 8 core operational cross-system mappings";
    return;
  }

  let lanes = [];
  if (currentView === "overview") {
    lanes = OVERVIEW_LANES;
  } else if (FLOW_VIEWS[currentView]) {
    lanes = FLOW_VIEWS[currentView];
  } else if (currentView.startsWith("schema:")) {
    const sc = currentView.split(":")[1];
    const meta = DATA.schemas[sc];
    lanes = [{
      title: `${meta.label} — ${meta.desc}`,
      color: meta.color,
      bg: meta.bg,
      border: meta.border,
      tables: DATA.tables.filter(t => t.schema === sc).map(t => t.id),
    }];
  }

  let shownCount = 0;
  lanes.forEach(lane => {
    const laneEl = document.createElement("section");
    laneEl.className = "lane";
    laneEl.style.background = lane.bg;
    laneEl.style.borderColor = lane.border;

    const titleEl = document.createElement("div");
    titleEl.className = "lane-title";
    titleEl.style.color = lane.color;
    titleEl.innerHTML = `<span class="dot" style="background:${lane.color}"></span>${lane.title}`;
    laneEl.appendChild(titleEl);

    const grid = document.createElement("div");
    grid.className = "lane-grid";
    lane.tables.forEach(id => {
      const t = TABLE_MAP.get(id);
      if (t) {
        grid.appendChild(renderCard(t, compact));
        shownCount++;
      }
    });
    laneEl.appendChild(grid);
    content.appendChild(laneEl);
  });

  document.getElementById("status-right").textContent = `Showing ${shownCount} tables · ${compact ? "Compact mode (click or switch to Flow/Schema tab for full columns)" : "Full column mode"}`;
  applyHighlight();
  requestAnimationFrame(drawLines);
}

function getRelatedSet(tableId) {
  const rel = new Set([tableId]);
  DATA.fks.forEach(f => {
    if (f.from_table === tableId) rel.add(f.to_table);
    if (f.to_table === tableId) rel.add(f.from_table);
  });
  return rel;
}

function applyHighlight() {
  const cards = document.querySelectorAll(".tbl-card");
  if (selectedTable) {
    const rel = getRelatedSet(selectedTable);
    cards.forEach(c => {
      const id = c.dataset.table;
      c.classList.toggle("selected", id === selectedTable);
      c.classList.toggle("related", id !== selectedTable && rel.has(id));
      c.classList.toggle("dimmed", !rel.has(id));
    });
    return;
  }
  if (searchQuery) {
    cards.forEach(c => {
      const t = TABLE_MAP.get(c.dataset.table);
      const hit = t.id.includes(searchQuery) || t.columns.some(col => col.name.includes(searchQuery));
      c.classList.remove("selected", "related");
      c.classList.toggle("dimmed", !hit);
    });
    return;
  }
  cards.forEach(c => c.classList.remove("selected", "related", "dimmed"));
}

function selectTable(id) {
  selectedTable = id;
  const t = TABLE_MAP.get(id);
  const insp = document.getElementById("inspector");
  insp.classList.remove("hidden");
  insp.classList.remove("collapsed");
  document.getElementById("insp-expand-btn").classList.add("hidden");
  document.getElementById("insp-title").textContent = t.id;
  document.getElementById("insp-sub").textContent = `${t.file} · ${t.columns.length} columns · ${t.checks_count} CHECK constraints`;

  const outgoing = DATA.fks.filter(f => f.from_table === id);
  const incoming = DATA.fks.filter(f => f.to_table === id);

  let html = "";
  if (outgoing.length) {
    html += `<div class="insp-sec"><h3>References (Outgoing FKs · ${outgoing.length})</h3>`;
    outgoing.forEach(f => {
      html += `<span class="fk-chip" onclick="jumpTo('${f.to_table}')"><code>${f.from_col}</code> → <strong>${f.to_table}</strong>.${f.to_col}${f.nullable ? " (nullable)" : ""}</span>`;
    });
    html += `</div>`;
  }
  if (incoming.length) {
    html += `<div class="insp-sec"><h3>Referenced By (Incoming FKs · ${incoming.length})</h3>`;
    incoming.forEach(f => {
      html += `<span class="fk-chip" onclick="jumpTo('${f.from_table}')"><strong>${f.from_table}</strong>.<code>${f.from_col}</code> → ${f.to_col}</span>`;
    });
    html += `</div>`;
  }

  html += `<div class="insp-sec"><h3>Columns (${t.columns.length})</h3>`;
  t.columns.forEach(c => {
    const badges = [
      c.pk ? `<span class="badge b-pk">PK</span>` : "",
      c.fk ? `<span class="badge b-fk">FK</span>` : "",
      (!c.pk && c.uq) ? `<span class="badge b-uq">UQ</span>` : "",
      (!c.pk && c.nn) ? `<span style="font-size:9px;color:#64748b;font-weight:700;">NN</span>` : "",
    ].join(" ");
    html += `<div class="insp-col">
      <span style="font-family:monospace;font-weight:600;">${c.name} ${badges}</span>
      <span style="font-family:monospace;font-size:11px;color:#64748b;">${c.type}</span>
    </div>`;
  });
  html += `</div>`;

  document.getElementById("insp-body").innerHTML = html;
  applyHighlight();
  requestAnimationFrame(drawLines);
}

function jumpTo(tableId) {
  const el = document.querySelector(`.tbl-card[data-table="${tableId}"]`);
  if (el) {
    selectTable(tableId);
    el.scrollIntoView({ behavior: "smooth", block: "center", inline: "center" });
  } else {
    const t = TABLE_MAP.get(tableId);
    if (!t) return;
    currentView = `schema:${t.schema}`;
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.toggle("active", b.dataset.view === currentView));
    render();
    selectTable(tableId);
  }
}

const LINE_PALETTE = [
  "#2563eb", // blue
  "#0f766e", // teal
  "#d97706", // amber
  "#7c3aed", // violet
  "#0284c7", // sky
  "#e11d48", // rose
  "#4f46e5", // indigo
  "#059669", // emerald
  "#c026d3", // fuchsia
  "#ea580c", // orange
  "#0891b2", // cyan
  "#65a30d", // lime
];

function roundPath(pts, r = 6) {
  if (pts.length < 2) return "";
  let d = `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`;
  for (let i = 1; i < pts.length - 1; i++) {
    const [px, py] = pts[i - 1];
    const [cx, cy] = pts[i];
    const [nx, ny] = pts[i + 1];
    const dx1 = cx - px, dy1 = cy - py;
    const dx2 = nx - cx, dy2 = ny - cy;
    const len1 = Math.hypot(dx1, dy1);
    const len2 = Math.hypot(dx2, dy2);
    if (len1 < 1 || len2 < 1) {
      d += ` L ${cx.toFixed(1)} ${cy.toFixed(1)}`;
      continue;
    }
    const rad = Math.min(r, len1 / 2, len2 / 2);
    const x1 = cx - (dx1 / len1) * rad;
    const y1 = cy - (dy1 / len1) * rad;
    const x2 = cx + (dx2 / len2) * rad;
    const y2 = cy + (dy2 / len2) * rad;
    d += ` L ${x1.toFixed(1)} ${y1.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`;
  }
  const last = pts[pts.length - 1];
  d += ` L ${last[0].toFixed(1)} ${last[1].toFixed(1)}`;
  return d;
}

function drawLines() {
  const svg = document.getElementById("fk-layer");
  const stage = document.getElementById("diagram-stage");
  svg.innerHTML = "";
  if (lineMode === "off" || currentView === "part-map") return;
  if (lineMode === "selected" && !selectedTable) return;

  const w = stage.scrollWidth;
  const h = stage.scrollHeight;
  svg.setAttribute("width", w);
  svg.setAttribute("height", h);
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);

  const stageRect = stage.getBoundingClientRect();
  const cardMap = new Map();
  const boxes = [];
  let minCardX = Infinity, maxCardX = -Infinity;

  document.querySelectorAll(".tbl-card").forEach(el => {
    const r = el.getBoundingClientRect();
    const box = {
      id: el.dataset.table,
      x: (r.left - stageRect.left) / zoom,
      y: (r.top - stageRect.top) / zoom,
      w: r.width / zoom,
      h: r.height / zoom,
    };
    box.cx = box.x + box.w / 2;
    box.cy = box.y + box.h / 2;
    box.r = box.x + box.w;
    box.b = box.y + box.h;
    cardMap.set(box.id, box);
    boxes.push(box);
    if (box.x < minCardX) minCardX = box.x;
    if (box.r > maxCardX) maxCardX = box.r;
  });

  if (!boxes.length) return;

  function segHitsBox(x1, y1, x2, y2, pad, ignoreA, ignoreB) {
    const sx = Math.min(x1, x2), ex = Math.max(x1, x2);
    const sy = Math.min(y1, y2), ey = Math.max(y1, y2);
    for (const bx of boxes) {
      if (bx.id === ignoreA || bx.id === ignoreB) continue;
      if (ex > bx.x - pad && sx < bx.r + pad && ey > bx.y - pad && sy < bx.b + pad) {
        return true;
      }
    }
    return false;
  }

  function routeClear(pts, ignoreA, ignoreB) {
    for (let i = 0; i < pts.length - 1; i++) {
      if (segHitsBox(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 3, ignoreA, ignoreB)) {
        return false;
      }
    }
    return true;
  }

  const defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
  LINE_PALETTE.forEach((col, i) => {
    defs.innerHTML += `
      <marker id="arr-p${i}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse">
        <path d="M 0 0 L 10 5 L 0 10 z" fill="${col}"/>
      </marker>
    `;
  });
  defs.innerHTML += `
    <marker id="arr-out" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 0 L 10 5 L 0 10 z" fill="#1d4ed8"/>
    </marker>
    <marker id="arr-in" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 0 L 10 5 L 0 10 z" fill="#059669"/>
    </marker>
  `;
  svg.appendChild(defs);

  const drawn = new Set();
  let pairIndex = 0;
  let leftTrack = 0, rightTrack = 0;

  DATA.fks.forEach(f => {
    if (f.from_table === f.to_table) return;
    const a = cardMap.get(f.from_table);
    const b = cardMap.get(f.to_table);
    if (!a || !b) return;

    const isOut = selectedTable && f.from_table === selectedTable;
    const isIn = selectedTable && f.to_table === selectedTable;
    if (selectedTable && !isOut && !isIn) return;

    const key = `${f.from_table}->${f.to_table}`;
    if (!selectedTable && drawn.has(key)) return;
    drawn.add(key);

    const pIdx = pairIndex % LINE_PALETTE.length;
    const lineColor = LINE_PALETTE[pIdx];
    const portOff = ((pairIndex % 5) - 2) * 5;
    pairIndex++;

    let pts = null;

    // 1. Direct horizontal if on roughly the same row and path is completely clear
    if (Math.abs(a.cy - b.cy) < Math.min(a.h, b.h) * 0.65) {
      const goRight = b.cx > a.cx;
      const x1 = goRight ? a.r : a.x;
      const x2 = goRight ? b.x : b.r;
      const y1 = a.cy + portOff;
      const y2 = b.cy + portOff;
      const cand = Math.abs(y1 - y2) < 4 ? [[x1, y1], [x2, y1]] : [[x1, y1], [(x1 + x2) / 2, y1], [(x1 + x2) / 2, y2], [x2, y2]];
      if (routeClear(cand, a.id, b.id)) pts = cand;
    }

    // 2. Clean 3-segment vertical gap channel (exit top/bottom -> open horizontal gap -> enter target top/bottom)
    if (!pts) {
      const goDown = b.cy > a.cy;
      const ax = a.cx + portOff;
      const bx = b.cx + portOff;
      const ay = goDown ? a.b : a.y;
      const by = goDown ? b.y : b.b;
      const midY = goDown ? a.b + (b.y - a.b) / 2 + ((pairIndex % 3) - 1) * 4 : a.y - (a.y - b.b) / 2 + ((pairIndex % 3) - 1) * 4;
      const cand = [[ax, ay], [ax, midY], [bx, midY], [bx, by]];
      if (Math.abs(by - ay) > 8 && routeClear(cand, a.id, b.id)) {
        pts = cand;
      }
    }

    // 3. Obstacle-free gutter bypass: step into the immediate gap above/below source,
    //    travel cleanly along the outer left or right highway gutter, re-enter target gap!
    if (!pts) {
      const avgX = (a.cx + b.cx) / 2;
      const midStageX = (minCardX + maxCardX) / 2;
      const useRight = avgX >= midStageX;
      const track = useRight ? (rightTrack++ % 10) : (leftTrack++ % 10);
      const gutterX = useRight
        ? maxCardX + 20 + track * 8
        : Math.max(8, minCardX - 20 - track * 8);

      const exitUpA = (pairIndex % 2 === 0 && a.y > 40) ? false : true;
      const gapOffsetA = 10 + ((pairIndex % 3) * 3);
      const gapOffsetB = 10 + (((pairIndex + 1) % 3) * 3);

      const startY = exitUpA ? a.y : a.b;
      const outY = exitUpA ? a.y - gapOffsetA : a.b + gapOffsetA;
      const endY = (b.cy > a.cy) ? b.y : b.b;
      const inY = (b.cy > a.cy) ? b.y - gapOffsetB : b.b + gapOffsetB;

      pts = [
        [a.cx + portOff, startY],
        [a.cx + portOff, outY],
        [gutterX, outY],
        [gutterX, inY],
        [b.cx + portOff, inY],
        [b.cx + portOff, endY],
      ];
    }

    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("class", "fk-line");
    path.setAttribute("d", roundPath(pts, 7));
    path.setAttribute("fill", "none");
    if (isOut) {
      path.setAttribute("stroke", "#1d4ed8");
      path.setAttribute("stroke-width", "2.6");
      path.setAttribute("stroke-opacity", "0.95");
      path.setAttribute("marker-end", "url(#arr-out)");
    } else if (isIn) {
      path.setAttribute("stroke", "#059669");
      path.setAttribute("stroke-width", "2.6");
      path.setAttribute("stroke-opacity", "0.95");
      path.setAttribute("marker-end", "url(#arr-in)");
    } else {
      path.setAttribute("stroke", lineColor);
      path.setAttribute("stroke-width", currentView === "overview" ? "1.3" : "1.8");
      path.setAttribute("stroke-opacity", currentView === "overview" ? "0.62" : "0.85");
      path.setAttribute("marker-end", `url(#arr-p${pIdx})`);
    }
    const title = document.createElementNS("http://www.w3.org/2000/svg", "title");
    title.textContent = `${f.from_table}.${f.from_col} → ${f.to_table}.${f.to_col}`;
    path.appendChild(title);
    svg.appendChild(path);
  });
}

document.getElementById("canvas-wrap").addEventListener("click", () => {
  if (selectedTable) {
    selectedTable = null;
    document.getElementById("inspector").classList.add("hidden");
    document.getElementById("inspector").classList.remove("collapsed");
    document.getElementById("insp-expand-btn").classList.add("hidden");
    applyHighlight();
    drawLines();
  }
});

init();
</script>
</body>
</html>
"""


def main() -> None:
    data = parse_sql_files()
    html = HTML_TEMPLATE.replace("__DATA_JSON__", json.dumps(data))
    OUT_FILE.write_text(html, encoding="utf-8")
    print(f"Generated {OUT_FILE}: {len(data['tables'])} tables, {len(data['fks'])} foreign keys")


if __name__ == "__main__":
    main()
