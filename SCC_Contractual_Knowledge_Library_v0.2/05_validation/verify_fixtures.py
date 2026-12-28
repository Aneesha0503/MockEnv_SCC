"""Standalone reference arithmetic oracle for normalized fixtures and internal consistency.
Not the mock generator or a production SCC evaluator. No source matching or legal validation.
Run: python 05_validation/verify_fixtures.py from the extracted library, or any cwd.
"""
from pathlib import Path
from decimal import Decimal, ROUND_HALF_UP
from datetime import date,timedelta
import calendar,json,re
from collections import Counter
ROOT=Path(__file__).resolve().parent.parent
D=Decimal
def load(p):return json.loads((ROOT/p).read_text(encoding='utf-8'))
def money(x):return str(x.quantize(D('0.01'),rounding=ROUND_HALF_UP))
def amount(x):return format(x.normalize(),'f')
def zero(x):return max(D('0'),x)
def status(x):return 'FAIL' if x>0 else 'PASS'
def iso(x):return date.fromisoformat(x)
def addmonths(d,n):
 y,m=divmod(d.year*12+d.month-1+n,12);m+=1
 return date(y,m,min(d.day,calendar.monthrange(y,m)[1]))
def calc(c,a):
    if c=='CHK-06':
        if a['required'] is False:return {'status':'NOT_APPLICABLE'}
        if a['required'] is None:return {'status':'INSUFFICIENT_EVIDENCE'}
        if not a['present']:return {'status':'FAIL' if a['search_complete'] else 'INSUFFICIENT_EVIDENCE'}
        gates=[a['match'],a['available_on_time'],a['valid']]
        return {'status':'FAIL' if False in gates else 'INSUFFICIENT_EVIDENCE' if None in gates else 'PASS'}
    if c=='CHK-14':
        if a['start'] is None:return {'status':'NEEDS_REVIEW'}
        start=iso(a['start']);end=addmonths(start,a['months']); result={'coverage_end_exclusive':end.isoformat()}
        if a['failure'] is None:return {'status':'NEEDS_REVIEW',**result}
        failures=[a['covered'] is False,a['attribution'] is False,a['excluded'] is True,not (start<=iso(a['failure'])<end)]
        if a['notice'] is not None and a['discovery'] is not None:failures.append(not (iso(a['discovery'])<=iso(a['notice'])<=iso(a['discovery'])+timedelta(days=a['notice_days'])))
        if any(failures):return {'status':'NOT_ELIGIBLE',**result}
        if any(a[k] is None for k in ('covered','attribution','excluded','discovery','notice')):return {'status':'NEEDS_REVIEW',**result}
        return {'status':'CANDIDATE_ELIGIBLE',**result}
    if c in ('CHK-07','CHK-08') and a['model']!='TIME_AND_MATERIALS':return {'status':'NOT_APPLICABLE'}
    if c!='CHK-08' and not a.get('complete',False):return {'status':'INSUFFICIENT_EVIDENCE'}
    if c in ('CHK-01','CHK-07'):
        expected=D(a['rate']) if c=='CHK-01' else D(a['base_rate'])*D(a['multiplier']);delta=D(a['billed_rate'])-expected
        qty=D(a['qty']);return {'status':'FAIL' if delta>0 else 'REVIEW_UNDERCHARGE' if delta<0 else 'PASS','potential_excess':money(zero(qty*delta))}
    if c=='CHK-02':
        remaining=zero(D(a['accepted'])+D(a['distinct_deviation'])-D(a['prior_billed']));excess=zero(D(a['qty'])-remaining)
        return {'status':status(excess),'unsupported_qty':amount(excess),'potential_excess':money(excess*D(a['rate']))}
    if c=='CHK-03':
        x=zero(D(a['required'])-D(a['accepted_replacement']));return {'status':'OPEN' if x>0 else 'PASS','open_qty':amount(x)}
    if c=='CHK-04':
        due=iso(a['trigger'])+timedelta(days=a['days']);asof=iso(a['as_of']);x=zero(D(a['required'])-D(a['accepted_as_of']))
        if x>0:s='OVERDUE' if asof>due else 'OPEN'
        else:s='CLOSED_LATE' if asof>due and D(a['accepted_by_due'])<D(a['required']) else 'PASS'
        return {'status':s,'due':due.isoformat(),'open_qty':amount(x)}
    if c=='CHK-05':
        x=zero(D(a['material']))+zero(D(a['freight'])-D(a['allowed_freight']));return {'status':status(x),'potential_excess':money(x)}
    if c=='CHK-08':
        x=max(0,a['billed_minutes']-max(0,a['eligible_minutes']-a['prior_minutes']));return {'status':status(x) if a['complete'] else 'PROVISIONAL','unsupported_minutes':x,'potential_excess':money(D(x)*D(a['rate'])/D(60))}
    if c=='CHK-09':
        # Assumes normalized union overlap count and remaining capacity. Do not add overlapping estimates.
        x=min(a['current_minutes'],max(0,a['current_minutes']+a['prior_effective_minutes']-a['capacity_minutes'],a['overlap_minutes']));return {'status':status(x),'duplicate_minutes':x}
    if c=='CHK-10':
        x=zero(D(a['minimum'])-D(a['actual']));return {'status':status(x),'shortfall':amount(x)}
    if c=='CHK-11':
        n=a['eligible_minutes'];d=a['downtime_minutes']
        if n<0 or d<0 or d>n:return {'status':'DATA_ERROR'}
        if n==0:return {'status':'NOT_EVALUABLE'}
        pct=D(100)*D(n-d)/D(n);return {'status':'PASS' if pct>=D(a['target_pct']) else 'FAIL','availability_pct':money(pct)}
    if c=='CHK-12':
        spend=zero(D(a['spend']));x=spend*D(a['rate_pct'])/D(100) if spend>=D(a['threshold']) else D(0)
        s='PROVISIONAL' if not a['period_closed'] else 'CALCULATED_ENTITLEMENT' if x>0 else 'PASS';return {'status':s,'entitlement':money(x)}
    if c in ('CHK-13','CHK-15'):
        x=zero(D(a['amount'])-D(a['settled']));over=zero(D(a['settled'])-D(a['amount']));s='REVIEW_OVER_SETTLEMENT' if over>0 else 'OVERDUE' if x>0 and iso(a['as_of'])>iso(a['due']) else 'OPEN' if x>0 else 'PASS'
        return {'status':s,'remaining':money(x),'over_settlement':money(over)}
    raise ValueError(c)

def structural():
    variants=load('02_knowledge/semantic_variants.json');families=load('02_knowledge/obligation_families.json');checks=load('02_knowledge/check_specifications.json');templates=load('02_knowledge/template_profiles.json');packs=load('03_contract_packs/pilot_packs.json');anchors=load('01_research_validation/trace_anchors.json');edges=load('04_evidence_mapping/evidence_relationships.json')
    ids=lambda a,k:{x[k] for x in a}
    vm={x['variant_id']:x for x in variants};tm={x['template_id']:x for x in templates};cm={x['check_id']:x for x in checks}
    assert len(vm)==len(variants) and len(tm)==len(templates)
    assert len(packs)==len(ids(packs,'pack_id'))
    assert len(anchors)==len(ids(anchors,'anchor_id'))
    assert len(families)==36 and len(templates)==26
    assert len(edges)==len(ids(edges,'mapping_id'))
    for v in variants:
        assert v['family_id'] in ids(families,'rule_id') and set(v['trace_anchors'])<=ids(anchors,'anchor_id')
        for w in v['wording_variants']:
            assert set(re.findall(r'\{\{([\w]+)\}\}',w['text']))==set(v['parameters'])
        for c in v['checks']:
            if c in ('support','extension'):continue
            assert c in cm,c
    for c in checks:
        assert set(c['semantic_variants'])<=set(vm)
    assert len([c for c in checks if c['priority']=='P0'])==15
    for p in packs:
        docs={d['doc_id']:d for d in p['document_versions']};assert len(docs)==len(p['document_versions'])
        for d in docs.values():
            assert d['parent_doc_id'] is None or d['parent_doc_id'] in docs
            assert d['template_id'] in tm
            assert iso(d['effective_from'])<iso(d['effective_to_exclusive'])
        selected=set()
        for cl in p['clause_instances']:
            v=vm[cl['variant_id']];assert cl['doc_id'] in docs
            assert v['family_id'] in tm[docs[cl['doc_id']]['template_id']]['candidate_family_ids'],cl
            assert set(cl['parameters'])==set(v['parameters'])
            for k,schema in v['parameters'].items():
                value=cl['parameters'][k];typ=schema['type']
                if typ.startswith('decimal_'):
                    assert isinstance(value,str) and D(value).is_finite() and D(value)>=0
                    if typ=='decimal_pct':assert D(value)<=100
                elif typ.startswith('int_'):assert type(value)==int and value>=0
                elif typ=='iso_date':iso(value)
                elif typ=='currency':assert re.fullmatch(r'[A-Z]{3}',value)
                else:assert isinstance(value,str) and value.strip()
            w=next(w['text'] for w in v['wording_variants'] if w['id']==cl['wording_id'])
            assert re.sub(r'\{\{([\w]+)\}\}',lambda m:str(cl['parameters'][m[1]]),w)==cl['rendered_clause']
            assert '{{' not in cl['rendered_clause']
            selected.add(v['variant_id'])
        # Pilot fixture-specific incompatibilities; NOT a general selector.
        for group in [('GD01-V01','GD01-V02'),('GD05-V01','GD05-V02','GD05-V03'),('GD06-V01','GD06-V02'),('GD07-V01','GD07-V02'),('SV02-V01','SV02-V02'),('SV06-V01','SV06-V02'),('RC01-V01','RC01-V02','RC01-V03'),('RC03-V01','RC03-V02','RC03-V03')]:assert len(selected.intersection(group))<=1
    # Explicit price basis and date boundary from goods fixture.
    rows=packs[0]['schedules']['price_rows']
    for test_date,expected in [('2026-06-30','2500.00'),('2026-07-01','2400.00'),('2026-12-31','2400.00')]:
        match=[r for r in rows if r['from']<=test_date<r['to_exclusive'] and r['basis']=='PO_ISSUE_DATE' and r['scope']=='BRG-A100/R2/PLANT-A'];assert len(match)==1 and match[0]['rate']==expected
    return {'families':len(families),'refined_families':len(ids(variants,'family_id')),'retained_not_refined':len(families)-len(ids(variants,'family_id')),'semantic_variants':len(variants),'wording_variants':sum(len(v['wording_variants']) for v in variants),'pilot_clause_instances':sum(len(p['clause_instances']) for p in packs),'variant_maturity':dict(Counter(v['maturity'] for v in variants)),'contract_profiles':len(templates),'pilot_packs':len(packs),'p0_check_specifications':15,'extension_check_specifications':5,'evidence_relationship_mappings':len(edges),'research_trace_anchors':len(anchors),'date_boundary_examples':3}

def main():
    summary=structural();f=load('05_validation/normalized_test_vectors.json');fail=[];assert len({x['fixture_id'] for x in f})==len(f)
    for x in f:
        actual=calc(x['check_id'],x['normalized_inputs'])
        if actual!=x['expected']:fail.append({'id':x['fixture_id'],'expected':x['expected'],'actual':actual})
    summary.update({'normalized_fixtures':len(f),'normalized_fixtures_passed':len(f)-len(fail),'normalized_fixture_failures':fail,'checks_exercised':len({x['check_id'] for x in f}),'adapter_acceptance_cases_not_executed':len(load('05_validation/adapter_acceptance_cases.json')),'scope':'Structural checks, date boundary checks, normalized arithmetic/status only. No actual source joins, extraction, clause semantic equivalence, business process simulator or production engine tested.'})
    print(json.dumps(summary,indent=2));(ROOT/'05_validation/validation_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    if fail:raise AssertionError(fail)
if __name__=='__main__':main()
