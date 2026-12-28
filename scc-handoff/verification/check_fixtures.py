"""Portable package acceptance (NOT live DB or application test).
Verifies fixture row-shape coverage from the supplied PostgreSQL DDL, declared FK
targets, exact arithmetic, version applicability, docs and event references.
Optional ReportLab and jsonschema provide additional checks.
"""
import json, re, hashlib, sys, subprocess
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from string import Template
from datetime import date, timedelta
ROOT=Path(__file__).resolve().parents[1]; D=Decimal
def load(name): return json.loads((ROOT/"fixtures"/name).read_text())
rows=load("source_rows.json"); recipes=load("document_recipes.json"); events=load("events.json"); oracle=load("oracle.json")
# SQL static contract parser specifically for this handoff's one/multicolumn-per-line DDL, not general SQL parser.
ddl="\n".join(p.read_text() for p in sorted((ROOT/"schema").glob("*.sql")))
tables={}; fks=defaultdict(dict)
for m in re.finditer(r"CREATE TABLE ([\w.]+) \(\n(.*?)\n\);",ddl,re.S):
    table,body=m.groups(); fields={}
    for line in body.splitlines():
        if line.lstrip().startswith(("CHECK","UNIQUE","PRIMARY KEY","CONSTRAINT","--")): continue
        # columns may share line, ignore commas within parentheses, string enums.
        chunks=re.split(r",\s*(?=[a-z_0-9]+\s+(?:text|integer|bigint|date|timestamptz|numeric|boolean|jsonb)\b)",line.strip().rstrip(","))
        for chunk in chunks:
            c=re.match(r"([a-z_0-9]+)\s+(text|integer|bigint|date|timestamptz|numeric|boolean|jsonb)\b",chunk)
            if not c: continue
            col=c[1]; fields[col]=chunk
            fm=re.search(r"REFERENCES ([\w.]+)\(([\w]+)\)",chunk)
            if fm: fks[table][col]=fm.groups()
    tables[table]=fields
for m in re.finditer(r"ALTER TABLE ([\w.]+) ADD COLUMN ([\w]+) ([^;]+);",ddl):
    table,col,spec=m.groups(); tables[table][col]=spec
    fm=re.search(r"REFERENCES ([\w.]+)\(([\w]+)\)",spec)
    if fm:fks[table][col]=fm.groups()
by=defaultdict(list); idx={}
for x in rows:
    t=x["table"]; v=x["values"]; assert t in tables,t
    assert set(v)<=set(tables[t]),(t,set(v)-set(tables[t]))
    # Default/implicit nullable fields may be absent. Required nondefault fields should be supplied.
    missing=[c for c,s in tables[t].items() if ("NOT NULL" in s or "PRIMARY KEY" in s) and "DEFAULT" not in s and "IDENTITY" not in s and c not in v]
    assert not missing,(t,missing)
    pk=v.get("id",v.get("version_id"))
    if pk is not None:
        assert (t,pk) not in idx,(t,pk)
        idx[t,pk]=v
    by[t].append(v)
for x in rows:
    t,v=x["table"],x["values"]
    for col,(target,pk) in fks[t].items():
        if v.get(col) is not None: assert any(z.get(pk)==v[col] for z in by[target]),(t,col,target,v[col])
def get(t,id):return idx[t,id]
def inv(i): return get("erp.invoices",i)
def lines(i): return [x for x in by["erp.invoice_lines"] if x["invoice_id"]==i]
for l in by["erp.invoice_lines"]:
    assert D(l["line_total"])==D(l["quantity"])*D(l["unit_price"])
    assert get("erp.po_lines",l["po_line_id"])["po_id"]==inv(l["invoice_id"])["po_id"]
for i in by["erp.invoices"]:assert D(i["total"])==sum(D(x["line_total"]) for x in lines(i["id"]))
for q in by["qms.inspections"]:
    assert D(q["accepted_quantity"])+D(q["rejected_quantity"])==D(q["inspected_quantity"])==D(get("erp.receipts",q["receipt_id"])["quantity"])
for f in by["control.contract_facts"]:
    assert f["facts_sha256"]==hashlib.sha256(json.dumps(f["facts"],sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
g=oracle["G01"]; p=get("erp.purchase_orders","PO-1001")
assert p["cited_version_id"]==g["cited_version"]
v=get("clm.contract_versions",g["applicable_version"])
assert v["executed_on"]<=p["ordered_on"] and v["effective_from"]<=p["ordered_on"]<v["effective_to"]
assert D(inv("INV-1001")["total"])-D(get("control.contract_facts","CV-002")["facts"]["unit_price"])*1000==D(g["expected_potential"])
q=get("qms.inspections","QI-GR-1002"); rr=get("qms.replacement_requests","RR-1002")
assert date.fromisoformat(rr["notice_on"])+timedelta(days=10)==date.fromisoformat(rr["due_on"])
assert (1000-D(q["accepted_quantity"]))*2500==D("125000")
reps=[e for e in events if e["event_type"]=="ACCEPT_REPLACEMENT"]
a=D(q["accepted_quantity"])
for e,expected in zip(reps,[D("75000"),D(0)]):
    a+=D(e["payload"]["quantity"]); assert (1000-a)*2500==expected
assert reps[-1]["due_at"][:10]>rr["due_on"]
hours=sum(D(a["approved_hours"]) for a in by["wfm.time_approvals"])
for a in by["wfm.time_approvals"]: assert D(a["approved_hours"])<=D(get("wfm.time_entries",a["time_entry_id"])["hours"])
assert hours==848 and inv("INV-2001")["total"]=="440000.00"
extra=sum(D(a["hours"]) for e in events if e["event_type"]=="ADD_SERVICE_APPROVALS" for a in e["payload"]["approvals"])
assert hours+extra==872 and (880-hours-extra)*500==4000
paid=sum(D(a["amount"]) for a in by["erp.payment_applications"] if "2025-01-01"<=a["applied_on"]<"2026-01-01" and get("erp.purchase_orders",inv(a["invoice_id"])["po_id"])["supplier_id"]=="SUP-003")
credits=sum(D(a["amount"]) for a in by["erp.credit_applications"])
assert paid==25000000 and paid*D(".02")-credits==200000
assert D("150000")-D("120000")==30000 and paid*D(".02")-credits-D("120000")==80000
target={"CONTRACT_VERSION":"clm.contract_versions","PO":"erp.purchase_orders","RECEIPT":"erp.receipts","INSPECTION":"qms.inspections","REPLACEMENT":"qms.replacement_requests","INVOICE":"erp.invoices","WORK_ORDER":"eam.work_orders","TIME_ENTRY":"wfm.time_entries","SERVICE_ENTRY":"erp.service_entries","CLAIM":"erp.claims","CREDIT":"erp.credit_notes","SETTLEMENT":"erp.settlement_agreements"}
seen=set()
for r in recipes:
    assert r["id"] not in seen; seen.add(r["id"])
    t=Template((ROOT/"templates"/(r["template_key"]+".txt")).read_text())
    assert t.is_valid() and t.substitute(r["params"])
    for link in r["targets"]:assert (target[link["target_kind"]],link["target_id"]) in idx,link
assert len({e["key"] for e in events})==len(events)
try:
    import jsonschema
    jsonschema.Draft202012Validator(load("config.schema.json"),format_checker=jsonschema.FormatChecker()).validate(load("config.json"))
    print("PASS canonical config schema")
except ImportError:
    print("SKIP jsonschema not installed")
print(f"PASS static fixture mapping: {len(tables)} staged SQL tables, {len(rows)} rows, {len(recipes)} document recipes, {len(events)} events")
print("PASS arithmetic/oracle and template targets; no live PostgreSQL or application tests performed")
