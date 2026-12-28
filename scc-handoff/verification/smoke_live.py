"""Live reference API smoke; run only on disposable local mock environment.
Requires SOURCE_API_KEY and ADMIN_API_KEY. --reset explicitly authorizes reset
through guarded admin API; otherwise expects empty environment. Never run on production.
Example: python verification/smoke_live.py --stage 2 --reset
"""
import argparse,json,os,time,urllib.request,urllib.error
from decimal import Decimal
from email.parser import BytesParser
from email import policy
from hashlib import sha256
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("--stage",type=int,choices=range(1,6),required=True);p.add_argument("--base",default="http://127.0.0.1:8080");p.add_argument("--reset",action="store_true");a=p.parse_args()
if not (a.base.startswith("http://127.0.0.1:") or a.base.startswith("http://localhost:")): raise SystemExit("Local loopback only")
source=os.environ["SOURCE_API_KEY"];admin=os.environ["ADMIN_API_KEY"]; assert source!=admin
D=Decimal
def call(path,role="source",body=None,raw=False,expect=(200,),method=None):
    key={"source":source,"admin":admin,"none":None}[role]
    headers={"Authorization":"Bearer "+key} if key else {}
    if body is not None: headers["Content-Type"]="application/json"
    req=urllib.request.Request(a.base+path,data=None if body is None else json.dumps(body).encode(),headers=headers,method=method or ("GET" if body is None else "POST"))
    try:
        with urllib.request.urlopen(req,timeout=90) as res: code=res.status; data=res.read()
    except urllib.error.HTTPError as e: code=e.code;data=e.read()
    assert code in expect,(path,code,data[:300])
    return data if raw else json.loads(data or b"{}")
prefix="/api/v1/"; ap=prefix+"admin/"
def one(path,id): return call(prefix+path+"/"+id)["data"]
def many(path):
    out=[];off=0
    while True:
        page=call(prefix+path+f"?limit=100&offset={off}")["data"]
        out+=page
        if len(page)<100:return out
        off+=len(page)
def pdf(id):
    x=call(prefix+"dms/documents/"+id+"/download",raw=True)
    assert x[:4]==b"%PDF" and sha256(x).hexdigest()==one("dms/documents",id)["sha256"]
    return x
def advance(to):
    return call(ap+"clock/advance","admin",{"expected_epoch":epoch,"to":to})
call("/healthz",role="none")
call(prefix+"erp/invoices",role="none",expect=(401,))
call(ap+"status",role="source",expect=(403,))
call(prefix+"control/contract-facts",expect=(404,))
st=call(ap+"status","admin"); previous_epoch=st["epoch"] or 0
if st["status"]!="EMPTY":
    if not a.reset: raise SystemExit("Environment not empty; use --reset ONLY on disposable test environment")
    call(ap+"reset","admin",{"expected_epoch":previous_epoch,"confirmation":"INVALID"},expect=(409,422))
    call(ap+"reset","admin",{"expected_epoch":previous_epoch,"confirmation":"RESET KAW MOCK"})
    st=call(ap+"status","admin")
r=call(ap+"initialize","admin",{"expected_epoch":st["epoch"] or 0,"config_id":None,"through_stage":a.stage,"confirm_reset":False},expect=(200,201,202))
for i in range(60):
    st=call(ap+"status","admin")
    if st["status"]=="READY": break
    if st["status"]=="FAILED": raise AssertionError(st)
    time.sleep(1)
else: raise AssertionError("Initialization did not reach READY")
epoch=st["epoch"]
assert one("clm/contract-versions","CV-002")["effective_from"]=="2026-12-01"
assert one("erp/purchase-orders","PO-1001")["cited_version_id"]=="CV-001"
assert D(one("erp/invoices","INV-1001")["total"])==2500000
assert D(one("qms/inspections","QI-GR-1001")["accepted_quantity"])==1000
pdf("DOC-CV-002");pdf("DOC-INV-1001")
print("PASS Stage 01 source rows, auth, PDFs and initialization")
if a.stage>=2:
    advance("2026-12-20T09:00:00Z")
    assert D(one("erp/invoices","INV-1002")["total"])==2500000
    attachment=pdf("DOC-INV-1002")
    advance("2026-12-20T09:10:00Z")
    emails=many("dms/emails"); assert len(emails)==1,emails
    m=BytesParser(policy=policy.default).parsebytes(call(prefix+"dms/documents/"+emails[0]["document_id"]+"/download",raw=True))
    assert any(x.get_payload(decode=True)==attachment for x in m.iter_attachments())
    call(ap+"events/invoice-1002/execute","admin",{"expected_epoch":epoch})
    assert len(many("dms/emails"))==1
    advance("2026-12-20T12:00:00Z")
    assert D(one("qms/inspections","QI-GR-1003")["accepted_quantity"])==20
    print("PASS Stage 02 invoice, actual EML attachment and first replacement")
    if a.stage>=3:
        hours=lambda:sum(D(x["approved_hours"]) for x in many("wfm/time-approvals"))
        assert hours()==848
        assert D(one("erp/service-entries","SES-001")["accepted_hours"])==880
        advance("2026-12-20T13:00:00Z"); assert hours()==872
        print("PASS Stage 03 service evidence checkpoint")
    if a.stage>=4:
        credits=lambda:sum(D(x["amount"]) for x in many("erp/credit-applications"))
        assert credits()==300000
        advance("2026-12-24T09:00:00Z")
        assert credits()==420000
        assert D(one("erp/settlement-agreements","SET-3002")["agreed_amount"])-D(one("erp/credit-applications","CA-3002")["amount"])==30000
        print("PASS Stage 04 settlement checkpoint")
    advance("2026-12-29T09:00:00Z")
    assert D(one("qms/inspections","QI-GR-1004")["accepted_quantity"])==30
    assert one("qms/replacement-requests","RR-1002")["due_on"]=="2026-12-26"
    print("PASS Stage 02 late replacement checkpoint")
if a.stage>=5:
    changes=call(prefix+"changes?limit=100")
    assert changes["epoch"]==epoch and changes["changes"]
    seq=[x["sequence"] for x in changes["changes"]]
    assert seq==sorted(set(seq))
    old_cursor=changes["next_cursor"]
    if a.reset:
        call(ap+"reset","admin",{"expected_epoch":epoch,"confirmation":"RESET KAW MOCK"})
        call(ap+"initialize","admin",{"expected_epoch":epoch,"config_id":None,"through_stage":a.stage,"confirm_reset":False},expect=(200,201,202))
        for i in range(60):
            if call(ap+"status","admin")["status"]=="READY":break
            time.sleep(1)
        else:raise AssertionError("Reset reinitialize failed")
        import urllib.parse
        call(prefix+"changes?cursor="+urllib.parse.quote(old_cursor,safe=""),expect=(409,))
    print("PASS Stage 05 change cursor" + (" and reset" if a.reset else " (reset NOT tested)"))
print("Smoke passed. Full stage gates still require server business/integration and browser tests.")
