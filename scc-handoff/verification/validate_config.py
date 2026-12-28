"""Reference typed config validator, read-only. Requires jsonschema.
Use in server or equivalent. No code execution, no clamping, no DB writes.
"""
from pathlib import Path
from datetime import date, datetime
from decimal import Decimal
import json,argparse
import jsonschema
ROOT=Path(__file__).resolve().parents[1]/"fixtures"
D=Decimal
def validate_config(body):
    canonical=json.loads((ROOT/"config.json").read_text())
    is_custom=isinstance(body,dict) and body.get("mode")=="CUSTOM_GOODS"
    schema=json.loads((ROOT/("custom_goods.schema.json" if is_custom else "config.schema.json")).read_text())
    errors=[{"path":".".join(map(str,e.absolute_path)) or "$","message":e.message} for e in jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).iter_errors(body)]
    derived={}
    def fail(path,message): errors.append({"path":path,"message":message})
    if errors:return {"valid":False,"errors":errors,"warnings":[],"derived":{}}
    if is_custom:
        if body["accepted_quantity"]>body["quantity"]:fail("accepted_quantity","Cannot exceed ordered/received quantity")
        for key in ("contract_price","po_price","invoice_price"):
            if not D(".01")<=D(body[key])<=D("1000000"):fail(key,"Price must be between INR 0.01 and 1,000,000")
        t=datetime.fromisoformat(body["business_start"].replace("Z","+00:00"))
        if not date(2025,1,1)<=t.date()<=date(2027,12,31):fail("business_start","Use date in supported synthetic period 2025–2027")
        if not errors:
            derived={"rejected_quantity":body["quantity"]-body["accepted_quantity"],"invoice_total":str((D(body["invoice_price"])*body["quantity"]).quantize(D(".01"), rounding="ROUND_HALF_UP"))}
    else:
        # Canonical scenario constants must stay fixed. Only the specific event rule delay/enabled
        # may change, and Stage 01-04 server additionally prevents config saves.
        for k,v in canonical.items():
            if k!="event_rules" and body[k]!=v:fail(k,"Canonical fixture constant; use custom goods mode for controlled variations")
        p=body["goods"]
        if D(p["accepted_initial"])>D(p["ordered_quantity"]):fail("goods.accepted_initial","Cannot exceed quantity")
        if not errors:derived={"rejected_quantity":int(p["ordered_quantity"])-int(p["accepted_initial"])}
    return {"valid":not errors,"errors":errors,"warnings":[],"derived":derived if not errors else {}}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("input",nargs="?",default=str(ROOT/"config.json"));a=p.parse_args()
    result=validate_config(json.loads(Path(a.input).read_text()))
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result["valid"] else 1)
