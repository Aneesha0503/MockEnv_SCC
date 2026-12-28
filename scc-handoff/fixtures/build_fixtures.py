"""Reference deterministic fixture compiler. Standard library only.
Run from any cwd. Outputs test inputs, not a live DB loader.
Rows grouped by stage; preserve insertion order or topologically sort by FK.
Document recipes reference rows; rendering creates dms documents/links, not fake hashes.
"""
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
from datetime import date, timedelta
import hashlib, json
P = Path(__file__).parent
D = Decimal
def money(v): return str(D(str(v)).quantize(D("0.01"), rounding=ROUND_HALF_UP))
def dump(name, payload):
    (P/name).write_text(json.dumps(payload, indent=2, ensure_ascii=False)+"\n",encoding="utf-8")
config=json.loads((P/"config.json").read_text())
# Canonical fixture numbers are fixed. User configuration can build other scenarios in separate runs.
rows=[]; recipes=[]; events=[]
def row(stage, table, **values):
    rows.append(dict(stage=stage, table=table, values=values)); return values
def doc(stage, id, template, day, title, targets, **params):
    recipes.append(dict(stage=stage,id=id,logical_key=id,version_no=1,template_key=template,issued_on=day,title=title,targets=[dict(target_kind=t,target_id=i) for t,i in targets],params={"title":title,"date":day,**params}))
def template(stage,key):
    row(stage,"control.template_versions",id=f"TV-{key}-1",template_key=key,version=1,content={"read_template_file":key+".txt"})
def contract(stage,id,supplier,plant,title,kind,start,end,versions):
    row(stage,"clm.contracts",id=id,supplier_id=supplier,plant_id=plant,title=title,kind=kind,starts_on=start,ends_on=end)
    for v in versions:
        version_id=v["id"]
        row(stage,"clm.contract_versions",**{k:x for k,x in v.items() if k not in ("facts","template")},contract_id=id)
        facts=v["facts"]
        hashed=hashlib.sha256(json.dumps(facts,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()
        row(stage,"control.contract_facts",version_id=version_id,template_version_id=f"TV-{v['template']}-1",facts=facts,facts_sha256=hashed)
        supplier_name=next(x["values"]["name"] for x in rows if x["table"]=="erp.suppliers" and x["values"]["id"]==supplier)
        doc(stage,"DOC-"+version_id,v["template"],v["executed_on"],title,[("CONTRACT_VERSION",version_id)],
            contract_id=id,version_id=version_id,buyer="Kaveri Auto Works",supplier=supplier_name,effective_from=v["effective_from"],effective_to=v["effective_to"] or end,**facts)
def po(stage,id,supplier,plant,version,day,item,q,price,due,uom):
    row(stage,"erp.purchase_orders",id=id,supplier_id=supplier,plant_id=plant,cited_version_id=version,ordered_on=day,currency="INR",status="APPROVED")
    row(stage,"erp.po_lines",id=id+"-1",po_id=id,line_no=1,item_id=item,quantity=str(q),uom=uom,unit_price=money(price),due_on=due)
    doc(stage,"DOC-"+id,"purchase_order",day,"Purchase Order "+id,[("PO",id)],po_id=id,supplier_id=supplier,version_id=version,item_id=item,quantity=str(q),uom=uom,unit_price=money(price),due_on=due)
def receipt(stage,id,line,day,quantity,accepted,rejected,reason):
    row(stage,"erp.receipts",id=id,po_line_id=line,received_on=day,quantity=str(quantity))
    row(stage,"qms.inspections",id="QI-"+id,receipt_id=id,inspected_on=day,inspected_quantity=str(quantity),accepted_quantity=str(accepted),rejected_quantity=str(rejected),sample_quantity=None,reason=reason,approved_by="Quality Supervisor")
    doc(stage,"DOC-QI-"+id,"inspection",day,"Inspection "+id,[("RECEIPT",id),("INSPECTION","QI-"+id)],receipt_id=id,po_line_id=line,received=str(quantity),accepted=str(accepted),rejected=str(rejected),reason=reason)
def invoice(stage,id,po_id,day,quantity,price,channel="PORTAL",service_entry=None):
    amt=money(D(str(quantity))*D(str(price)))
    row(stage,"erp.invoices",id=id,po_id=po_id,invoice_no=id,invoice_on=day,received_on=day,currency="INR",status="APPROVED",total=amt,submission_channel=channel)
    args=dict(id=id+"-1",invoice_id=id,line_no=1,po_line_id=po_id+"-1",quantity=str(quantity),unit_price=money(price),line_total=amt)
    if service_entry: args["service_entry_id"]=service_entry
    row(stage,"erp.invoice_lines",**args)
    doc(stage,"DOC-"+id,"invoice",day,"Invoice "+id,[("INVOICE",id)],invoice_id=id,po_id=po_id,quantity=str(quantity),unit_price=money(price),total=amt,channel=channel)
def payment(stage,id,supplier,invoice_id,day,amount):
    row(stage,"erp.payments",id=id,supplier_id=supplier,paid_on=day,currency="INR",amount=money(amount))
    row(stage,"erp.payment_applications",id=id+"-A",payment_id=id,invoice_id=invoice_id,applied_on=day,amount=money(amount))
    for entry in rows:
        if entry["table"]=="erp.invoices" and entry["values"]["id"]==invoice_id:
            entry["values"]["status"]="PAID" if D(entry["values"]["total"])==D(str(amount)) else "PART_PAID"
def event(key,stage,event_type,day,payload):
    events.append(dict(key=key,stage=stage,event_type=event_type,due_at=day,payload=payload))
for s,key in [(1,"supply"),(1,"amendment"),(1,"purchase_order"),(1,"inspection"),(1,"invoice"),(2,"replacement_notice"),(2,"invoice_email"),(3,"services"),(3,"service_completion"),(3,"timesheet"),(3,"service_approval"),(4,"rebate"),(4,"credit"),(6,"sla"),(6,"warranty")]:
    template(s,key)
row(1,"reference.plants",id="PL-01",code="KAW-C01",name="Central Assembly Plant",city="Chennai (fictional site)")
row(1,"reference.plants",id="PL-02",code="KAW-P01",name="Powertrain Plant",city="Pune (fictional site)")
row(1,"erp.suppliers",id="SUP-001",name="Apex Braking Components",category="GOODS",email="billing@apex.example",active=True)
row(3,"erp.suppliers",id="SUP-002",name="Precision Plant Services",category="SERVICES",email="billing@precision.example",active=True)
row(4,"erp.suppliers",id="SUP-003",name="Titan Steel Supply",category="GOODS",email="billing@titan.example",active=True)
row(1,"reference.items",id="MAT-001",name="Brake caliper assembly",kind="GOODS",uom="EA")
row(3,"reference.items",id="SVC-001",name="Plant maintenance technician",kind="SERVICE",uom="HOUR")
row(4,"reference.items",id="MAT-002",name="Automotive grade steel",kind="GOODS",uom="KG")
contract(1,"CON-001","SUP-001","PL-01","Brake Component Supply Agreement","SUPPLY","2026-01-01","2027-01-01",[
    dict(id="CV-001",version_no=1,executed_on="2025-12-20",effective_from="2026-01-01",effective_to="2026-12-01",predecessor_id=None,status="SUPERSEDED",template="supply",facts=dict(item_id="MAT-001",unit_price="2500.00",uom="EA",replacement_days=10,delivery_target="98%",payment_eligibility="accepted quantities only",payment_days=30)),
    dict(id="CV-002",version_no=2,executed_on="2026-11-25",effective_from="2026-12-01",effective_to="2027-01-01",predecessor_id="CV-001",status="EXECUTED",template="amendment",facts=dict(item_id="MAT-001",unit_price="2400.00",uom="EA",prior_price="2500.00",prior_version="CV-001",replacement_days=10,delivery_target="98%",payment_eligibility="accepted quantities only",payment_days=30))
])
# G01: PO stale price and cited old version; actual amendment effective from Dec 1.
po(1,"PO-1001","SUP-001","PL-01","CV-001","2026-12-03","MAT-001",1000,2500,"2026-12-10","EA")
receipt(1,"GR-1001","PO-1001-1","2026-12-10",1000,1000,0,"Accepted")
invoice(1,"INV-1001","PO-1001","2026-12-11",1000,2500)
# G02/G03: correct amended price (avoid unrelated pricing discrepancy), 50 rejects. Original fixture discrepancy = 120k, not 125k.
# To preserve original 125k anchor, create a separate effective agreement with price 2500.
contract(2,"CON-002","SUP-001","PL-02","Brake Component Supply Agreement — Powertrain","SUPPLY","2026-01-01","2027-01-01",[
    dict(id="CV-003",version_no=1,executed_on="2025-12-20",effective_from="2026-01-01",effective_to="2027-01-01",predecessor_id=None,status="EXECUTED",template="supply",facts=dict(item_id="MAT-001",unit_price="2500.00",uom="EA",replacement_days=10,delivery_target="98%",payment_eligibility="accepted quantities only",payment_days=30))
])
po(2,"PO-1002","SUP-001","PL-02","CV-003","2026-12-05","MAT-001",1000,2500,"2026-12-15","EA")
receipt(2,"GR-1002","PO-1002-1","2026-12-16",1000,950,50,"Surface defects")
row(2,"qms.replacement_requests",id="RR-1002",inspection_id="QI-GR-1002",notice_on="2026-12-16",due_on="2026-12-26",requested_quantity="50")
doc(2,"DOC-RR-1002","replacement_notice","2026-12-16","Supplier rejection notice",[("REPLACEMENT","RR-1002"),("INSPECTION","QI-GR-1002")],request_id="RR-1002",receipt_id="GR-1002",quantity="50",due_on="2026-12-26",reason="Surface defects")
event("invoice-1002",2,"CREATE_INVOICE","2026-12-20T09:00:00Z",dict(id="INV-1002",po_id="PO-1002",invoice_on="2026-12-20",received_on="2026-12-20",quantity="1000",unit_price="2500.00",submission_channel="EMAIL"))
event("replacement-20",2,"ACCEPT_REPLACEMENT","2026-12-20T12:00:00Z",dict(receipt_id="GR-1003",request_id="RR-1002",quantity="20"))
event("replacement-30",2,"ACCEPT_REPLACEMENT","2026-12-29T09:00:00Z",dict(receipt_id="GR-1004",request_id="RR-1002",quantity="30"))
# S01: five resources, 106 x 8 hours. Recorded work dates are before invoice. Later approved substitute/offsite work adds 24.
contract(3,"CON-003","SUP-002","PL-01","Plant Maintenance Services Agreement","SERVICES","2026-01-01","2027-01-01",[
    dict(id="CV-004",version_no=1,executed_on="2025-12-20",effective_from="2026-01-01",effective_to="2027-01-01",predecessor_id=None,status="EXECUTED",template="services",facts=dict(item_id="SVC-001",unit_price="500.00",uom="HOUR",payment_eligibility="approved supported billable hours; authorized substitution and offsite work permitted",payment_days=30,role="Maintenance Technician"))
])
po(3,"PO-2001","SUP-002","PL-01","CV-004","2026-10-25","SVC-001",880,500,"2026-11-30","HOUR")
row(3,"eam.assets",id="AS-001",plant_id="PL-01",name="Assembly line conveyor A",commissioned_on="2025-01-01")
row(3,"eam.work_orders",id="WO-001",asset_id="AS-001",po_line_id="PO-2001-1",opened_on="2026-11-01",closed_on="2026-11-30",description="Preventive maintenance and line support")
rows_service=[]
for i in range(1,7):
    rid=f"RES-{i:03}"; aid=f"ASS-{i:03}"
    row(3,"wfm.resources",id=rid,supplier_id="SUP-002",name=f"Fictional Technician {i}",role="Maintenance Technician")
    row(3,"wfm.assignments",id=aid,resource_id=rid,work_order_id="WO-001",starts_on="2026-11-01",ends_on="2026-11-30")
for i in range(106):
    person=i%5+1; day=(date(2026,11,1)+timedelta(days=i//5)).isoformat(); tid=f"TE-{i+1:04}"
    row(3,"wfm.time_entries",id=tid,assignment_id=f"ASS-{person:03}",work_on=day,hours="8.00",work_kind="ONSITE")
    row(3,"wfm.time_approvals",id="APR-"+tid,time_entry_id=tid,approved_hours="8.00",approved_on="2026-11-30",approved_by="Maintenance Supervisor",reason="Approved on-site shift")
    rows_service.append(f"{tid} | RES-{person:03} | {day} | 8.00 | approved")
row(3,"eam.completions",id="COMP-001",work_order_id="WO-001",completed_on="2026-11-30",summary="Maintenance tasks accepted, underlying time records retained separately",accepted_by="Maintenance Supervisor")
row(3,"erp.service_entries",id="SES-001",po_line_id="PO-2001-1",completion_id="COMP-001",accepted_hours="880.00",accepted_on="2026-12-01",approved_by="ERP Service Owner")
invoice(3,"INV-2001","PO-2001","2026-12-02",880,500,service_entry="SES-001")
doc(3,"DOC-COMP-001","service_completion","2026-11-30","Maintenance completion report",[("WORK_ORDER","WO-001")],work_order_id="WO-001",asset_id="AS-001",summary="Preventive maintenance and support completed.",accepted_by="Maintenance Supervisor")
doc(3,"DOC-TIME-001","timesheet","2026-11-30","Approved timesheet rollup",[("WORK_ORDER","WO-001")],work_order_id="WO-001",approved_hours="848.00",entry_lines="\n".join(rows_service))
event("add-service-evidence",3,"ADD_SERVICE_APPROVALS","2026-12-20T13:00:00Z",dict(work_order_id="WO-001",approvals=[
    dict(id="TE-0201",assignment_id="ASS-006",work_on="2026-11-23",hours="8.00",kind="SUBSTITUTE"),
    dict(id="TE-0202",assignment_id="ASS-006",work_on="2026-11-24",hours="8.00",kind="SUBSTITUTE"),
    dict(id="TE-0203",assignment_id="ASS-001",work_on="2026-11-25",hours="8.00",kind="OFFSITE")]))
# R01: paid eligible spend Jan-Dec 2025, 11 x 2m plus 3m. Invoice paid in period, no credits against these.
contract(4,"CON-004","SUP-003","PL-01","Steel Supply and Annual Rebate Agreement","REBATE","2025-01-01","2027-01-01",[
    dict(id="CV-005",version_no=1,executed_on="2024-12-20",effective_from="2025-01-01",effective_to="2027-01-01",predecessor_id=None,status="EXECUTED",template="rebate",facts=dict(item_id="MAT-002",unit_price="100.00",uom="KG",rate="2%",period_from="2025-01-01",period_to="2026-01-01",due_on="2026-03-31",basis="net paid eligible steel spend for period; exclude returns, credits, taxes and non-steel lines"))
])
for n in range(1,13):
    day=f"2025-{n:02d}-01"; receipt_day=f"2025-{n:02d}-05"; invoice_day=f"2025-{n:02d}-10"; paid_day=f"2025-{n:02d}-20"; q=20000 if n<12 else 30000
    pid=f"PO-3{n:03}"; iid=f"INV-3{n:03}"
    po(4,pid,"SUP-003","PL-01","CV-005",day,"MAT-002",q,100,receipt_day,"KG")
    receipt(4,f"GR-3{n:03}",pid+"-1",receipt_day,q,q,0,"Accepted")
    invoice(4,iid,pid,invoice_day,q,100)
    payment(4,f"PAY-3{n:03}","SUP-003",iid,paid_day,q*100)
# Later invoice outside eligible period, positive balance for rebate credit applications.
po(4,"PO-3013","SUP-003","PL-01","CV-005","2026-12-01","MAT-002",20000,100,"2026-12-05","KG")
receipt(4,"GR-3013","PO-3013-1","2026-12-05",20000,20000,0,"Accepted")
invoice(4,"INV-3013","PO-3013","2026-12-08",20000,100)
row(4,"erp.claims",id="CLM-3001",contract_version_id="CV-005",supplier_id="SUP-003",claim_kind="REBATE",period_from="2025-01-01",period_to="2026-01-01",opened_on="2026-03-15",claimed_amount="300000.00",approved_amount="300000.00",status="CLOSED")
row(4,"erp.settlement_agreements",id="SET-3001",claim_id="CLM-3001",agreed_on="2026-12-09",agreed_amount="300000.00")
row(4,"erp.credit_notes",id="CR-3001",supplier_id="SUP-003",settlement_id="SET-3001",issued_on="2026-12-10",currency="INR",amount="300000.00",reason="Partial annual rebate")
row(4,"erp.credit_applications",id="CA-3001",credit_id="CR-3001",invoice_id="INV-3013",applied_on="2026-12-15",amount="300000.00")
doc(4,"DOC-CR-3001","credit","2026-12-10","Credit Note CR-3001",[("CREDIT","CR-3001")],credit_id="CR-3001",supplier_id="SUP-003",amount="300000.00",reason="Partial annual rebate")
event("rebate-claim-approve",4,"CREATE_APPROVED_CLAIM","2026-12-21T09:00:00Z",dict(id="CLM-3002",contract_version_id="CV-005",supplier_id="SUP-003",period_from="2025-01-01",period_to="2026-01-01",claimed_amount="200000.00",approved_amount="180000.00"))
event("rebate-settlement",4,"AGREE_SETTLEMENT","2026-12-22T09:00:00Z",dict(id="SET-3002",claim_id="CLM-3002",amount="150000.00"))
event("rebate-issue-credit",4,"ISSUE_CREDIT","2026-12-23T09:00:00Z",dict(id="CR-3002",settlement_id="SET-3002",supplier_id="SUP-003",amount="150000.00"))
event("rebate-apply-credit",4,"APPLY_CREDIT","2026-12-24T09:00:00Z",dict(id="CA-3002",credit_id="CR-3002",invoice_id="INV-3013",amount="120000.00"))
dump("source_rows.json", rows)
dump("document_recipes.json", recipes)
dump("events.json",events)
dump("oracle.json",{
    "private_test_only":True,
    "G01":{"invoice_id":"INV-1001","applicable_version":"CV-002","cited_version":"CV-001","expected_potential":"100000.00"},
    "G02_G03":{"invoice_id":"INV-1002","applicable_version":"CV-003","initial":"125000.00","after_20":"75000.00","after_30":"0.00","replacement_due_on":"2026-12-26","last_replacement_on":"2026-12-29","historically_late":True},
    "S01_S02":{"invoice_id":"INV-2001","billed_hours":"880.00","initial_approved":"848.00","after_evidence":"872.00","initial":"16000.00","after":"4000.00"},
    "R01_R03":{"contract_version":"CV-005","eligible_paid_spend":"25000000.00","rate":"0.02","entitlement":"500000.00","initial_applied":"300000.00","initial_outstanding":"200000.00","new_claim":"200000.00","new_approved":"180000.00","new_agreed":"150000.00","new_issued":"150000.00","new_applied":"120000.00","new_settlement_remaining":"30000.00","overall_unrecovered_entitlement":"80000.00"}
})
print(f"Compiled {len(rows)} input rows, {len(recipes)} document recipes and {len(events)} event definitions")
