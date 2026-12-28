"""Checks all native templates and exercises the reference layout binder using non-business dummy data."""
import json, tempfile, hashlib, collections, pathlib, zipfile
from docx import Document
from render_template import ROOT, load_catalog, validate_template, render, all_paragraphs, paragraph_text
cat=load_catalog()
paths=set()
tests=0
for key,m in cat.items():
    f=ROOT/m['path']
    assert f not in paths;paths.add(f)
    assert hashlib.sha256(f.read_bytes()).hexdigest()==m['sha256']
    with zipfile.ZipFile(f) as z: assert z.testzip() is None
    d=Document(f);validate_template(d,m)
    values={x['data_key']:'TEST' for x in m['fields'].values() if not x['optional']}
    ss={s['data_key']:['Structural verification only.','Second paragraph.'] for i,s in enumerate(m['sections']) if i%2==0}
    tt={t['data_key']:[{c['field']:f'TEST-{n+1}' for c in t['columns']} for n in range(2)] for t in m['tables'] if not t['optional']}
    with tempfile.TemporaryDirectory() as td:
        dest=render(key,{'fields':values,'sections':ss,'tables':tt},pathlib.Path(td)/'out.docx')
        result=Document(dest)
        text='\n'.join(paragraph_text(p) for p in all_paragraphs(result))
        assert '{{' not in text and '}}' not in text
        assert text.count('Structural verification only.')==len(ss)
        for t in tt:
            assert 'TEST-2' in text
        tests+=1
    try: 
        with tempfile.TemporaryDirectory() as td:render(key,{'fields':{},'sections':{},'tables':{}},pathlib.Path(td)/'bad.docx')
    except ValueError:pass
    else: raise AssertionError('Invalid empty input unexpectedly rendered '+key)
summary={'templates':len(cat),'unique_profile_ids':len(set(m['profile_id'] for m in cat.values())),
         'contract_templates':sum(m['category']=='contract' for m in cat.values()),
         'evidence_templates':sum(m['category']=='enterprise_evidence' for m in cat.values()),
         'template_marker_and_table_checks_passed':len(cat),'layout_binder_positive_cases_passed':tests,
         'empty_input_rejected':len(cat),'scope':'Native package readability, SHA-256, marker/manifest equality, heading anchors, repeat row structures, optional removal, two-row fill, rejection of empty input. No semantic/financial/contract decision or legal validation.'}
(ROOT/'validation_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
