"""Reference *layout binder*, not the SCC business-rule/contract composer.
Requires python-docx. The caller owns legal/commercial meaning, applicability, dates and totals.
"""
import argparse, copy, json, re
from pathlib import Path
from docx import Document
from docx.table import Table
from docx.oxml.ns import qn

ROOT=Path(__file__).resolve().parents[1]
MARK=re.compile(r'\{\{([a-z0-9_]+)\}\}')

def load_catalog(root=ROOT):
    return {m['template_id']:m for m in json.loads((root/'template_catalog.json').read_text())}

def all_paragraphs(doc):
    for root in [doc.element.body]+[sec.header._element for sec in doc.sections]+[sec.footer._element for sec in doc.sections]:
        yield from root.iter(qn('w:p'))

def texts(node):
    return [x for x in node.iter(qn('w:t'))]

def paragraph_text(p):
    return ''.join(x.text or '' for x in texts(p))

def validate_template(doc,meta):
    from collections import Counter
    found=Counter(token for p in all_paragraphs(doc) for token in MARK.findall(paragraph_text(p)))
    declared=list(meta['fields'])+[s['token'] for s in meta['sections']]+[c['token'] for t in meta['tables'] for c in t['columns']]
    if found!=Counter(declared): raise ValueError(f"Marker mismatch for {meta['template_id']}: {found-Counter(declared)}, {Counter(declared)-found}")
    body=doc.element.body
    for s in meta['sections']:
        target=[p for p in body if p.tag==qn('w:p') and paragraph_text(p)=='{{'+s['token']+'}}']
        if len(target)!=1 or paragraph_text(target[0].getprevious())!=s['heading']: raise ValueError('Invalid section anchor: '+s['token'])
    for spec in meta['tables']:
        tables=[t for t in doc.tables if t._tbl.xpath('./w:tblPr/w:tblCaption[@w:val="'+spec['table_id']+'"]')]
        if len(tables)!=1: raise ValueError('Invalid table anchor '+spec['table_id'])
        tbl=tables[0]
        if len(tbl.rows)!=2 or [c.text for c in tbl.rows[1].cells]!=['{{'+c['token']+'}}' for c in spec['columns']]: raise ValueError('Invalid row prototype '+spec['table_id'])
        if paragraph_text(tbl._tbl.getprevious())!=spec['heading']: raise ValueError('Invalid table heading '+spec['table_id'])
    return found

def assign(p,token,value):
    marker='{{'+token+'}}'
    for x in texts(p):
        if marker in (x.text or ''):
            x.text=x.text.replace(marker,str(value))
            x.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
            return True
    return False

def plain(value):
    if isinstance(value,(list,dict,tuple)): raise ValueError('Expected scalar, got structured value')
    if value is None: return ''
    value=str(value)
    if '{{' in value or '}}' in value or '\n' in value or '\r' in value: raise ValueError('Scalar includes marker or line break')
    return value

def render(template_id,payload,out,root=ROOT):
    meta=load_catalog(root)[template_id]
    doc=Document(root/meta['path']);validate_template(doc,meta)
    values=payload.get('fields',{}); sections=payload.get('sections',{}); rdata=payload.get('tables',{})
    field_names={x['data_key'] for x in meta['fields'].values()}
    section_names={x['data_key'] for x in meta['sections']}
    table_names={x['data_key'] for x in meta['tables']}
    for actual,allowed,key in [(values,field_names,'fields'),(sections,section_names,'sections'),(rdata,table_names,'tables')]:
        if set(actual)-allowed: raise ValueError(f'Unknown {key}: {set(actual)-allowed}')
    if set(payload)-{'fields','sections','tables'}:raise ValueError('Unknown payload group')
    for token,field in meta['fields'].items():
        val=plain(values.get(field['data_key']))
        if not val and not field['optional']: raise ValueError('Missing required field '+field['data_key'])
        if not any(assign(p,token,val) for p in all_paragraphs(doc)): raise ValueError('Missing field anchor '+token)
    # Work only with atomic body blocks (each marker immediately follows its own heading).
    body=doc.element.body; kept=0
    for s in meta['sections']:
        p=next(x for x in body if x.tag==qn('w:p') and paragraph_text(x)=='{{'+s['token']+'}}')
        h=p.getprevious()
        paras=sections.get(s['data_key'],[])
        if isinstance(paras,str):paras=[paras]
        paras=[plain(x) for x in paras if x]
        if not paras:
            if not s['optional']:raise ValueError('Missing required section '+s['data_key'])
            body.remove(h);body.remove(p);continue
        if s['kind']=='contract_section':
            kept+=1
            for node in texts(h):
                if re.match(r'^\d+\. ',node.text or ''):node.text=re.sub(r'^\d+\. ',f'{kept}. ',node.text)
        # Reset the marker visual treatment for the actual inserted prose.
        prototype=copy.deepcopy(p)
        def render_para(node,val):
            assign(node,s['token'],val)
            for rpr in node.iter(qn('w:rPr')):
                for child in list(rpr):
                    if child.tag in (qn('w:color'),qn('w:i')):rpr.remove(child)
        render_para(p,paras[0])
        prev=p
        for val in paras[1:]:
            new=copy.deepcopy(prototype);render_para(new,val);prev.addnext(new);prev=new
    for spec in meta['tables']:
        table=next(t for t in doc.tables if t._tbl.xpath('./w:tblPr/w:tblCaption[@w:val="'+spec['table_id']+'"]'))
        rows=rdata.get(spec['data_key'],[])
        if not rows:
            if not spec['optional']:raise ValueError('Missing required table '+spec['data_key'])
            body.remove(table._tbl.getprevious());body.remove(table._tbl);continue
        fields={c['field'] for c in spec['columns']}
        proto=copy.deepcopy(table.rows[spec['repeat_row_index']]._tr)
        table._tbl.remove(table.rows[spec['repeat_row_index']]._tr)
        for row in rows:
            if set(row)!=fields: raise ValueError(f'{spec["data_key"]}: supply every field (explicit null allowed); expected {fields}, got {set(row)}')
            tr=copy.deepcopy(proto);table._tbl.append(tr)
            for col in spec['columns']:
                if not assign(tr,col['token'],plain(row[col['field']])):raise ValueError('Missing table marker')
    unresolved=[paragraph_text(p) for p in all_paragraphs(doc) if MARK.search(paragraph_text(p))]
    if unresolved:raise ValueError('Unresolved tags: '+str(unresolved))
    out=Path(out);out.parent.mkdir(parents=True,exist_ok=True);doc.save(out);return out

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('template_id');p.add_argument('payload',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    print(render(a.template_id,json.loads(a.payload.read_text()),a.out))
