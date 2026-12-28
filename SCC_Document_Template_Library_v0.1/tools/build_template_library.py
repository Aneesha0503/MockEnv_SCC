import json, re, math, copy, pathlib, hashlib
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.section import WD_ORIENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT=pathlib.Path.cwd()
OUT=ROOT/'SCC_Document_Template_Library_v0.1'
PROFILES=json.loads((ROOT/'SCC_Contractual_Knowledge_Library_v0.2/02_knowledge/template_profiles.json').read_text())
EVIDENCE=json.loads((ROOT/'SCC_Contract_and_Enterprise_Corpus_v0.1/04_machine_readable/enterprise_evidence_catalogue.json').read_text())
VARIANTS={v['variant_id']:v for v in json.loads((ROOT/'SCC_Contractual_Knowledge_Library_v0.2/02_knowledge/semantic_variants.json').read_text())}
THEMES={
 'legal':dict(font='Liberation Serif',head='Liberation Serif',ink='202630',accent='253B54',pale='F0F3F6',line='A5AFBA',title=25),
 'corporate':dict(font='Liberation Sans',head='Liberation Sans',ink='192B35',accent='164D59',pale='E9F2F0',line='92B0B4',title=24),
 'schedule':dict(font='Liberation Sans',head='Liberation Sans',ink='293241',accent='324761',pale='EDF1F6',line='A8B6C6',title=22),
 'letter':dict(font='Liberation Serif',head='Liberation Serif',ink='2C2925',accent='6C4737',pale='F5F0EC',line='B8A99B',title=24),
 'finance':dict(font='Liberation Sans',head='Liberation Sans',ink='1B2A3A',accent='193B61',pale='EDF3F8',line='A7B7CA',title=27),
 'quality':dict(font='Liberation Sans',head='Liberation Sans',ink='25382F',accent='35624D',pale='EEF4EF',line='A3B7A9',title=23),
 'operations':dict(font='Liberation Sans',head='Liberation Sans',ink='242C35',accent='47566A',pale='EEF1F4',line='B1BAC4',title=23),
}
# A specification carries no clause prose. Sections are labels/insertion slots; tables are typed row prototypes.
def t(name, cols, key='schedule', optional=False):
 return dict(name=name,columns=cols.split() if isinstance(cols,str) else cols,key=key,optional=optional)
def v(code,label,theme,sections,tables,context,focus=None,order='after',letter=False):
 return dict(code=code,label=label,theme=theme,sections=sections.split('|'),tables=tables,context=context,focus_variants=focus or [],table_order=order,letter=letter)
# Every A profile follows the applicable knowledge-library section inventory; alternates alter coverage or arrangement.
ALT={
 'G01':[
 v('B','Schedule-led commercial framework','corporate','Parties and agreement scope|Incorporated documents and precedence|Call-off and delivery framework|Pricing and invoicing|Quality and acceptance|Change, term and termination', [t('Schedule A — Product scope','product_id description site_id uom price_schedule_id quality_schedule_id'),t('Schedule B — Incorporated agreements','document_id document_title precedence_scope effective_from','related_docs',True)],'Framework with separate pricing and quality instruments',order='before'),
 v('C','Compact purchase framework','legal','Agreement scope and duration|Order formation and releases|Delivery and acceptance|Commercial terms|Quality remedies and exceptions|Changes and notices',[t('Covered goods','product_id description uom site_id price_schedule_id')],'Compact order-oriented terms; separate legal prose from schedule')],
 'G02':[v('B','Production parts — lot traceability','corporate','Part scope and controlled revisions|Forecast and release authorization|Incoming inspection and dispositions|Batch traceability and certificates|Deviation and corrective action|Engineering change',[t('Part and revision register','product_id part_revision material_grade site_id certificate_type'),t('Quality control plan','product_id inspection_plan_id characteristic traceability_ref','quality_plan',True)],'Production material and lot-specific evidence', ['GD08-V01','GD08-V02','GD05-V01'])],
 'G03':[v('B','Catalog and approved substitution','schedule','Supply scope and catalog validity|Order and availability|Substitution authorizations|Pricing and extras|Acceptance and warranty',[t('Authorized catalog','sku_id description uom unit_price currency valid_from valid_to'),t('Approved substitution register','sku_id alternate_sku approval_ref valid_from','substitutes',True)],'Catalog supply with optional authorized alternatives',order='before')],
 'G05':[v('B','Installation and milestone acceptance','corporate','Equipment and installation scope|Delivery and site readiness|Installation and commissioning|Testing and acceptance|Milestone billing|Warranty and handover',[t('Equipment register','asset_id model serial_number site_id'),t('Acceptance and payment milestones','milestone_id deliverable_id target_date acceptance_criteria fee currency','milestones')],'Equipment delivery with staged acceptance', ['SV10-V01','RC03-V01','RC04-V01'])],
 'G06':[v('B','Inspection and corrective action annexes','quality','Controlled specification and certificates|Inspection and release|Deviations and acceptance|Nonconformance notification|Replacement and cost allocation|Corrective action and escalation',[t('Product quality requirements','product_id revision inspection_plan_id certificate_type'),t('Remedy and evidence matrix','defect_class remedy_type trigger_event due_days evidence_required','remedies',True)],'Quality agreement with separate product and remedy schedules',['GD05-V01','GD06-V01','GD07-V01','GD08-V01'],order='before')],
 'S01':[v('B','Service framework with work authorizations','corporate','Contract scope|Work authorization and incorporated SOWs|Delivery and acceptance|Commercial model and invoicing|Change approval and notices|Effective term and closure',[t('Authorized service categories','sow_id service_category pricing_model site_id rate_card_id'),t('Approval responsibilities','activity_code approval_role evidence_type','approvals',True)],'Framework for individually authorized service orders',order='before')],
 'S02':[v('B','Staffed site scope and coverage','corporate','Service objectives and site scope|Included and excluded tasks|Coverage, shifts and qualifications|Substitute and dependency management|Deliverable and acceptance evidence|Change and handover',[t('Staffing coverage','site_id role_code shift_id minimum_count qualification_type'),t('Task and acceptance matrix','deliverable_id activity_code frequency acceptance_criteria','deliverables',True)],'Staffing-oriented SOW',['SV07-V01','SV07-V02'])],
 'S03':[
 v('B','Asset availability schedule','schedule','Measurement scope and calendar|Availability metric definition|Eligible downtime and exclusions|Evidence and review|Remedies and dispute handling',[t('Asset availability targets','asset_id metric_id target unit period calendar_id measurement_source'),t('Service credit matrix','band_id lower_threshold upper_threshold rate_pct cap','credit_bands',True)],'Asset-level availability or fleet aggregation when authorized',['SV06-V01','SV06-V02','RC06-V01'],order='before'),
 v('C','Response and restoration commitments','corporate','Severity classification|Notification and response measurement|Restoration measurement and pause rules|Escalation and evidence|Review and consequences',[t('Incident severity commitments','severity response_target restoration_target time_unit calendar_id'),t('Exception approval','exception_type approval_role evidence_required','exceptions',True)],'Response and restoration structure; content may require library extension')],
 'S04':[v('B','Asset coverage and exclusions matrix','corporate','Service coverage and term|Preventive maintenance|Breakdown restoration|Labor and spare-parts inclusion|Evidence and acceptance|Fixed fee and exclusions',[t('Covered asset register','asset_id site_id pm_interval service_scope annual_fee currency'),t('Parts coverage matrix','asset_class part_category coverage_status evidence_required','parts')],'Comprehensive asset coverage configuration')],
 'S05':[v('B','Hourly labor and separately approved spares','corporate','Authorized maintenance scope|Labor hours and eligibility|Approval and acceptance evidence|Spares and reimbursable costs|Invoices and settlement|Duration and changes',[t('Labor rate schedule','role_code activity_code rate uom currency'),t('Approved separate costs','cost_category approval_required evidence_required','extras',True)],'Time-based maintenance; parts separate only if authorized',['SV01-V01','SV02-V01'])],
 'S06':[v('B','Role rate card and task eligibility','schedule','Work authorization|Authorized roles and activities|Time and location evidence|Premium and overtime authorization|Invoice substantiation|Changes and exceptions',[t('Role/activity rate card','role_code activity_code rate uom currency overtime_rule'),t('Activity authorization','activity_code work_location approval_gate evidence_required','eligibility',True)],'Role- and activity-specific billing',['SV01-V01','SV01-V02','SV02-V01','SV02-V02'],order='before')],
 'S07':[v('B','Milestone and acceptance schedule','corporate','Project scope and dependencies|Deliverables and acceptance|Milestone fee and invoice release|Change requests|Handover and closure',[t('Milestone acceptance and billing','milestone_id deliverable_id acceptance_criteria target_date fee currency'),t('Customer dependencies','dependency_id responsible_party required_by acceptance_ref','dependencies',True)],'Deliverable-driven rather than hourly billing',['SV10-V01'],order='before')],
 'C01':[v('B','Site and revision price matrix','schedule','Incorporation and scope|Price applicability event|Currency and units|Approval and version control',[t('Approved part prices','product_id part_revision site_id uom unit_price currency valid_from valid_to'),t('Applicability exceptions','scope_id price_basis_event approval_ref','exceptions',True)],'Site-, part- and revision-scoped rates',['GD01-V01','GD01-V02','RC07-V01'],order='before')],
 'C02':[v('B','Role, activity and premium rate card','schedule','Applicable service engagement|Rate applicability and unit|Activity and premium eligibility|Approval and validity',[t('Standard role rates','role_code activity_code rate uom currency valid_from valid_to'),t('Authorized premium rates','role_code condition premium_rate uom approval_ref','premiums',True)],'Separate premium schedule only if terms authorize it',['SV01-V01','SV01-V02'],order='before')],
 'C03':[
 v('B','Threshold rebate','legal','Eligible purchases and exclusions|Threshold and rate|Calculation and review|Credit settlement and exceptions',[t('Threshold and rate schedule','period_start period_end threshold rate_pct currency calculation_method')],'Single threshold; retrospective or incremental variant explicitly selected',['RC01-V01','RC01-V02','RC02-V01','RC02-V02','RC10-V01']),
 v('C','Tiered rebate schedule','schedule','Eligibility and measurement period|Tier selection and calculation|Adjustments and reconciliation|Settlement and review',[t('Volume tiers','lower_inclusive upper_exclusive rate_pct calculation_method eligible_scope'),t('Excluded purchase categories','category_code exclusion_reason evidence_ref','exclusions',True)],'Tier-based commercial incentive',['RC01-V03','RC02-V01','RC02-V02','RC10-V01'],order='before')],
 'C05':[
 v('B','Commissioning coverage and approved remedies','corporate','Asset coverage and start event|Covered causes and exclusions|Claim notification and evidence|Supplier attribution and approval|Repair, replacement or settlement|Acceptance and closure',[t('Covered asset warranty','asset_or_product_id commissioning_ref duration_months notice_days remedy_type'),t('Remedy authorization','remedy_type approval_role completion_basis closure_evidence','remedies',True)],'Commissioning-based warranty candidate',['RC03-V01','RC04-V01','RC10-V01']),
 v('C','Component warranty and cost recovery','legal','Covered product population|Coverage trigger and limits|Failure attribution and exclusions|Claim and notice|Authorized reimbursement or replacement|Closure',[t('Warranty coverage matrix','asset_or_product_id start_event duration_months covered_causes exclusions remedy_type notice_days'),t('Cost recovery categories','cost_category eligibility_condition cap evidence_required','costs',True)],'Component or asset warranty with separately scoped monetary remedies',['RC03-V01','RC03-V02','RC04-V01','RC10-V01'])],
 'L01':[v('B','Schedule revision letter','letter','Background and referenced instrument|Scope of revised rows|Effective event and approval|Unchanged terms and exceptions',[t('Authorized schedule replacement','row_ref scope_id prior_value new_value applicability_event effective_from')],'Prospective schedule-specific change; retrospective changes require explicit compatible variant',['RC07-V01','RC07-V02'],order='before',letter=True)],
}
# Optional evidence layout variants: hold different operational facts, not merely different color.
EALT={
 'E01':[('B','Service purchase order','finance','Service scope and authorization', 'po_line_id product_id part_revision ordered_qty uom unit_price delivery_due net_amount'.split(),['service_description','service_period','acceptance_reference'], 'Service order; service identifiers use the mapped product_id field; verify source data schema')],
 'E04':[('B','Warehouse receiving slip','operations','Receiving details','grn_line_id po_line_id product_id batch_no received_qty uom receipt_status'.split(),['warehouse_location','delivery_document_ref'],'Receiving slip with dock and shipment references')],
 'E05':[('B','Lot disposition sheet','quality','Lot observations and release decision','inspection_line_id grn_line_id product_id batch_no inspected_qty accepted_qty rejected_qty held_qty uom defect_code disposition'.split(),['sampling_details','inspection_findings'],'Lot-level control with disposition summary')],
 'E11':[
 ('B','Goods commercial invoice','finance','Goods supplied','invoice_line_id po_line_id product_or_activity_id quantity uom unit_rate net_amount tax_amount'.split(),['delivery_reference','payment_terms'],'Goods-only invoice; service-entry references not displayed'),
 ('C','Service billing statement','corporate','Accepted service activities','invoice_line_id service_entry_line_id po_line_id product_or_activity_id quantity uom unit_rate net_amount tax_amount'.split(),['service_period','work_reference','payment_terms'],'Time/activity or deliverable invoice, with service evidence references'),
 ('D','Schedule-linked consolidated invoice','finance','Billing allocations','invoice_line_id po_line_id service_entry_line_id product_or_activity_id quantity uom unit_rate net_amount tax_amount'.split(),['billing_period','schedule_reference','payment_terms'],'Consolidated billing with source allocation references')],
 'E13':[('B','Credit memo — application statement','finance','Original line and credit application','credit_line_id original_line_id reason_code net_credit tax_credit applied_amount settlement_date'.split(),['application_reference','reversal_reference'],'Credit and application separately displayed')],
 'E17':[('B','Field technician job sheet','operations','Work carried out and materials','activity_id work_performed result parts_used quantity work_hours acceptance_status'.split(),['arrival_and_departure','customer_observation'],'Field service report with customer acceptance')],
 'E18':[('B','Weekly activity timesheet','operations','Time entries','time_entry_id work_date work_order_id activity_id start_time end_time break_minutes billable_hours approval_status'.split(),['worker_name','week_reference'],'Weekly time entries and approval')],
 'E23':[('B','Warranty claim form','quality','Findings and requested remedy','evidence_id evidence_type record_ref finding review_status proposed_remedy'.split(),['failure_description','commissioning_reference','requested_resolution'],'Claim form with explicit evidence references')],
}
ALIAS={'uom':'UOM','sku_id':'SKU','po_id':'PO no.','po_line_id':'PO line','grn_id':'GRN no.','grn_line_id':'GRN line','asn_id':'ASN no.','ncr_id':'NCR no.','ses_id':'SES no.','ses_line_id':'SES line','ppap':'PPAP','site_id':'Site','product_id':'Item / part','part_revision':'Part rev.','provider_id':'Service provider','supplier_id':'Supplier ID','buyer_id':'Buyer ID','contract_id':'Agreement no.','unit_price':'Unit price','unit_rate':'Unit rate','invoice_id':'Invoice no.','invoice_line_id':'Line no.','product_or_activity_id':'Item / activity','net_amount':'Net amount','tax_amount':'Tax amount','ordered_qty':'Order qty','received_qty':'Received qty','shipped_qty':'Shipped qty','confirmed_qty':'Confirmed qty','accepted_qty':'Accepted qty','rejected_qty':'Rejected qty','held_qty':'Held qty','inspected_qty':'Inspected qty','rate_pct':'Rate (%)','weight_pct':'Weight (%)','cap_pct':'Cap (%)','lower_inclusive':'From (incl.)','upper_exclusive':'To (excl.)','valid_to':'Valid to','valid_from':'Valid from','expiry_date':'Expiry date','duration_months':'Months','effective_date':'Effective date','iso':'ISO'}
def label(s):
 return ALIAS.get(s,s.replace('_',' ').capitalize())
def slug(s):return re.sub(r'[^A-Za-z0-9]+','_',s).strip('_')
def xmltag(tag,**kw):
 e=OxmlElement('w:'+tag)
 for k,x in kw.items():e.set(qn('w:'+k),str(x))
 return e
def shade(cell,fill):cell._tc.get_or_add_tcPr().append(xmltag('shd',fill=fill))
def setfont(run,style,size=None,color=None,bold=False,italic=False):
 run.font.name=style['font'];run.font.size=Pt(size or 10.5);run.font.color.rgb=RGBColor.from_string(color or style['ink']);run.bold=bold;run.italic=italic
def field(p,key):
 p.add_run('{{'+key+'}}')
def pagefield(p):
 for item in [xmltag('fldChar',fldCharType='begin'),xmltag('instrText'),xmltag('fldChar',fldCharType='end')]:
  if item.tag==qn('w:instrText'):item.text=' PAGE '
  p.add_run()._r.append(item)
def pstyle(p,before=0,after=4,keep=False):
 pf=p.paragraph_format;pf.space_before=Pt(before);pf.space_after=Pt(after);pf.keep_with_next=keep
def celltext(cell,s,theme,size=9,bold=False,color=None):
 p=cell.paragraphs[0];pstyle(p,0,0);setfont(p.add_run(str(s)),theme,size,color,bold);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
 return p
def bordertable(table,theme,border='single'):
 tblPr=table._tbl.tblPr
 b=xmltag('tblBorders')
 for edge in ['top','left','bottom','right','insideH','insideV']:
  b.append(xmltag(edge,val=border,sz='5',color=theme['line']))
 tblPr.append(b)
 margins=xmltag('tblCellMar')
 for a in ['top','bottom','left','right']:margins.append(xmltag(a,w='90' if a in ('left','right') else '70',type='dxa'))
 tblPr.append(margins)
def table_widths(tbl,widths):
 tbl.autofit=False
 for i,w in enumerate(widths):
  tbl.columns[i].width=Inches(w)
  for c in tbl.columns[i].cells:c.width=Inches(w)
def setrow(row,header=False):
 p=row._tr.get_or_add_trPr();p.append(xmltag('cantSplit'))
 if header:p.append(xmltag('tblHeader'))
def caption_table(tbl,key):tbl._tbl.tblPr.append(xmltag('tblCaption',val=key))
def field_meta(m,key,field,label_,kind='text',optional=False):
 m['fields'][key]={'data_key':field,'label':label_,'type':kind,'optional':optional}
 return '{{'+key+'}}'
def fld(m,field,label_=None,optional=False):
 key='f%02d'%(len(m['fields'])+1)
 return field_meta(m,key,field,label_ or label(field),optional=optional)
def heading(doc,txt,theme,small=False):
 p=doc.add_paragraph();pstyle(p,9 if not small else 7,3,True);r=p.add_run(txt);setfont(r,theme,10.5 if small else 12,theme['accent'],True);return p
def title(doc,txt,theme,tag=None):
 p=doc.add_paragraph();pstyle(p,3,6,True);p.alignment=WD_ALIGN_PARAGRAPH.CENTER if theme['font']=='Liberation Serif' and theme['accent']=='253B54' else WD_ALIGN_PARAGRAPH.LEFT;setfont(p.add_run(txt),theme,theme['title'],theme['accent'],True)
 if tag:
  p=doc.add_paragraph();pstyle(p,0,9,True);setfont(p.add_run(tag),theme,10,theme['ink'])
def init_doc(m,theme,wide):
 doc=Document()
 sec=doc.sections[0]
 sec.page_width=Inches(11.69 if wide else 8.27);sec.page_height=Inches(8.27 if wide else 11.69)
 if wide:sec.orientation=WD_ORIENT.LANDSCAPE
 sec.left_margin=Inches(.65 if wide else .77);sec.right_margin=sec.left_margin;sec.top_margin=Inches(.75);sec.bottom_margin=Inches(.7)
 sec.header_distance=Inches(.3);sec.footer_distance=Inches(.28)
 width=sec.page_width.inches-sec.left_margin.inches-sec.right_margin.inches
 normal=doc.styles['Normal'];normal.font.name=theme['font'];normal.font.size=Pt(11 if m['category']=='contract' else 10);normal.font.color.rgb=RGBColor.from_string(theme['ink'])
 normal.paragraph_format.space_after=Pt(5);normal.paragraph_format.line_spacing=1.08
 hp=sec.header.paragraphs[0];pstyle(hp,0,0)
 setfont(hp.add_run(fld(m,'issuer_name','Issuing organization')),theme,10,theme['accent'],True)
 setfont(hp.add_run('  |  '+('Commercial agreements' if m['category']=='contract' else 'Business records')),theme,9,theme['ink'])
 ppr=hp._p.get_or_add_pPr();pbd=xmltag('pBdr');pbd.append(xmltag('bottom',val='single',sz='8',space='6',color=theme['accent']));ppr.append(pbd)
 foot=sec.footer.paragraphs[0];pstyle(foot,0,0);setfont(foot.add_run(''),theme,8,'6D7885')
 setfont(foot.add_run(m['template_id']+'   |   Page '),theme,8,theme['accent']);pagefield(foot)
 doc.core_properties.title=m['title'];doc.core_properties.subject='SCC document template';doc.core_properties.author='SCC Template Library'
 return doc,width
def meta_grid(doc,m,theme,width,fields,cols=2):
 # Row pairs: labels on pale cell, actual value placeholder in same cell on second line.
 rows=math.ceil(len(fields)/cols); tbl=doc.add_table(rows=rows,cols=cols);tbl.alignment=WD_TABLE_ALIGNMENT.CENTER
 table_widths(tbl,[width/cols]*cols);bordertable(tbl,theme);caption_table(tbl,'metadata_'+str(len(m['fields'])))
 for i,f in enumerate(fields):
  if isinstance(f,str):f=(f,label(f),False)
  key,l,opt=f
  c=tbl.cell(i//cols,i%cols);shade(c,theme['pale'])
  p=c.paragraphs[0];pstyle(p,0,1);setfont(p.add_run(l.upper()),theme,8,theme['accent'],True)
  p=c.add_paragraph();pstyle(p,0,0);setfont(p.add_run(fld(m,key,l,opt)),theme,10)
 for row in tbl.rows:setrow(row)
 return tbl
def party_cards(doc,m,theme,width,labels):
 tbl=doc.add_table(rows=1,cols=2);table_widths(tbl,[width/2]*2);bordertable(tbl,theme);caption_table(tbl,'parties')
 for i,(key,heading_,opt) in enumerate(labels):
  c=tbl.cell(0,i);shade(c,theme['pale'])
  p=c.paragraphs[0];pstyle(p,0,4);setfont(p.add_run(heading_.upper()),theme,9,theme['accent'],True)
  p=c.add_paragraph();pstyle(p,0,2);setfont(p.add_run(fld(m,key+'_name',heading_+' legal name',opt)),theme,11,theme['ink'],True)
  p=c.add_paragraph();pstyle(p,0,0);setfont(p.add_run(fld(m,key+'_address',heading_+' address',True)),theme,9)
 setrow(tbl.rows[0])
def totals_box(doc,m,theme,width,fields):
 tbl=doc.add_table(rows=len(fields),cols=2);tbl.alignment=WD_TABLE_ALIGNMENT.RIGHT
 table_widths(tbl,[width*.26,width*.24]);bordertable(tbl,theme);caption_table(tbl,'totals')
 for i,(key,opt) in enumerate(fields):
  fill=theme['accent'] if i==len(fields)-1 else theme['pale'];col='FFFFFF' if i==len(fields)-1 else theme['ink']
  for j in range(2):shade(tbl.cell(i,j),fill)
  celltext(tbl.cell(i,0),label(key),theme,10,True,col)
  p=celltext(tbl.cell(i,1),fld(m,key,label(key),opt),theme,10,True,col);p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
  setrow(tbl.rows[i])
def note_block(doc,m,theme,head,key,optional=True,kind='section'):
 # The heading and the immediately succeeding standalone marker paragraph form an atomic block.
 sk='s%02d'%(len(m['sections'])+1)
 p=heading(doc,head,theme);p._p.get_or_add_pPr().append(xmltag('keepNext'))
 p=doc.add_paragraph();pstyle(p,0,6);setfont(p.add_run('{{'+sk+'}}'),theme,11,'556374',False,True)
 m['sections'].append({'token':sk,'data_key':key,'heading':head,'optional':optional,'kind':kind,'block_rule':'remove immediately preceding heading and marker paragraph if omitted; otherwise replace marker with styled paragraphs'})
def weights(cols):
 return [1.9 if any(k in c for k in ('description','criterion','criteria','requirement','finding','condition','exclusion','action','characteristic','work_performed','requested_deviation','scope','consequence')) else 1.3 if ('date' in c or 'ref' in c or 'datetime' in c or 'identifier' in c or 'status' in c or 'amount' in c) else 1 for c in cols]
def schedule(doc,m,theme,width,spec):
 cols=spec['columns']; i=len(m['tables'])+1; tid='t%02d'%i
 head=heading(doc,spec['name'],theme,True)
 tbl=doc.add_table(rows=2,cols=len(cols));tbl.alignment=WD_TABLE_ALIGNMENT.CENTER
 ws=weights(cols);total=sum(ws);table_widths(tbl,[width*w/total for w in ws]);bordertable(tbl,theme);caption_table(tbl,tid)
 row_keys=[]
 for j, col in enumerate(cols,1):
  h=tbl.cell(0,j-1);shade(h,theme['accent']);celltext(h,label(col),theme,8.3 if len(cols)>=8 else 9,True,'FFFFFF')
  token=f'{tid}r{j:02d}';celltext(tbl.cell(1,j-1),'{{'+token+'}}',theme,8.3 if len(cols)>=8 else 9,False,'556374')
  row_keys.append({'token':token,'field':col,'label':label(col)})
 setrow(tbl.rows[0],True);setrow(tbl.rows[1])
 m['tables'].append({'table_id':tid,'data_key':spec['key'],'heading':spec['name'],'columns':row_keys,'optional':spec['optional'],'repeat_row_index':1,'repeat_header':True,'rule':'clone prototype row per supplied record; replace each short token with column field; remove heading and table if optional and empty'})
def sign(doc,m,theme,width,roles):
 heading(doc,'Authorization' if m['category']=='contract' else 'Record authorization',theme,True)
 tbl=doc.add_table(rows=1,cols=len(roles));table_widths(tbl,[width/len(roles)]*len(roles));bordertable(tbl,theme);caption_table(tbl,'authorization')
 for i,role in enumerate(roles):
  cell=tbl.cell(0,i);p=cell.paragraphs[0];pstyle(p,0,4);setfont(p.add_run(role),theme,9,theme['accent'],True)
  for kind,title_ in [('name','Name'),('designation','Position'),('date','Date'),('status','Decision / status')]:
   p=cell.add_paragraph();pstyle(p,0,1);setfont(p.add_run(title_+': '),theme,9);setfont(p.add_run(fld(m,slug(role).lower()+'_'+kind,role+' '+title_,True)),theme,9)
  p=cell.add_paragraph();pstyle(p,5,0);setfont(p.add_run('Signature: _____________________'),theme,9)
 setrow(tbl.rows[0])
def manifest_base(cat,profile,variant,title_,theme,context):
 return {'schema_version':'1.0','template_id':profile+'-'+variant,'profile_id':profile,'variant_code':variant,'category':cat,'title':title_,'theme':theme,'intended_context':context,'fields':{},'sections':[],'tables':[],'maturity':'layout_ready_content_not_bound'}
def finish(doc,m):
 folder=OUT/'templates'/('contracts' if m['category']=='contract' else 'enterprise_evidence')/m['profile_id']
 folder.mkdir(parents=True,exist_ok=True)
 name=m['template_id']+'_'+slug(m['title'])+'.docx';p=folder/name;doc.save(p)
 m['path']=str(p.relative_to(OUT));m['sha256']=hashlib.sha256(p.read_bytes()).hexdigest()
 return m
# Contract heading labels are structural only. No clause is implicitly inserted when template selected.
def make_contract(p,var):
 theme=THEMES[var['theme']];m=manifest_base('contract',p['template_id'],var['code'],p['title'],var['theme'],var['context'])
 m['variant_name']=var['label'];m['knowledge_profile_id']=p['template_id'];m['candidate_family_ids']=p['candidate_family_ids'];m['refined_variant_ids']=p['refined_variant_ids'];m['structure_focus_variant_ids']=var['focus_variants']
 m['selection_note']='Document-level candidates/focus are advisory, not allowed-combination rules. The engine selects explicit compatible clauses, binds and routes them to sections. Focus does not authorize unverified variants.'
 m['source_profile_status']=p['status']
 wide=max(len(x['columns']) for x in var['tables'])>=9
 doc,width=init_doc(m,theme,wide)
 title(doc,p['title'],theme,None)
 if var['letter']:
  meta_grid(doc,m,theme,width,[('document_id','Amendment no.',False),('parent_contract_id','Agreement reference',False),('issued_on','Issued on',False),('effective_from','Effective date',False)])
 else:
  meta_grid(doc,m,theme,width,[('document_id','Agreement / document no.',False),('document_version','Revision',False),('parent_contract_id','Parent / framework reference',True),('issued_on','Issue date',False),('effective_from','Effective from',False),('effective_to','Effective to',True)],3)
 heading(doc,'Contracting parties',theme)
 party_cards(doc,m,theme,width,[('buyer','Buyer / customer',False),('supplier','Supplier',False)])
 if var['table_order']=='before':
  for s in var['tables']:schedule(doc,m,theme,width,s)
 for j,s in enumerate(var['sections'],1):
  note_block(doc,m,theme,f'{j}. {s[0].upper()+s[1:]}',slug(s).lower(),True,'contract_section')
 if var['table_order']=='after':
  for s in var['tables']:schedule(doc,m,theme,width,s)
 sign(doc,m,theme,width,['For the buyer','For the supplier'])
 return finish(doc,m)
FIN={'E01','E11','E12','E13','E20','E22'}
QUAL={'E05','E06','E07','E08','E09','E14','E23'}
def make_evidence(p,alt=None):
 code,label_,theme_name,table_name,lines,extras,context=alt or ('A','Standard record','finance' if p['template_id'] in FIN else 'quality' if p['template_id'] in QUAL else 'operations','Line details',p['line_fields'],[],p['source_system']+' record')
 # invoice and PO get recognizable transaction presentation and totals.
 theme=THEMES[theme_name]
 m=manifest_base('enterprise_evidence',p['template_id'],code,p['title'],theme_name,context)
 m['variant_name']=label_;m['source_system']=p['source_system'];m['rule_ids']=p['rule_ids'];m['source_header_fields']=p['header_fields'];m['source_line_fields']=p['line_fields'];m['omitted_source_line_fields']=sorted(set(p['line_fields'])-set(lines));m['extra_presentation_fields']=extras
 m['note']='Record fields are observed source evidence, not contractual ground truth. Added display fields and field omissions need adapter review.'
 wide=len(lines)>=10
 doc,width=init_doc(m,theme,wide)
 title(doc,p['title'],theme,None)
 headers=list(p['header_fields'])
 totals=[x for x in headers if x in ('net_total','tax_total','gross_total','credit_total')]
 headers=[x for x in headers if x not in totals]
 # Document reference and issue data grouped and party panels for commercial records.
 if p['template_id'] in {'E01','E11','E13'}:
  meta_grid(doc,m,theme,width,[(x,label(x),False) for x in headers],3 if wide or len(headers)>=6 else 2)
  heading(doc,'Bill to / sold to' if p['template_id']=='E11' else 'Commercial parties',theme,True)
  party_cards(doc,m,theme,width,[('supplier','Supplier / issuer',True),('buyer','Bill to' if p['template_id']=='E11' else 'Buyer / customer',True)])
  if p['template_id']=='E01':
   meta_grid(doc,m,theme,width,[('ship_to_address','Ship-to address',True),('buyer_contact','Purchasing contact',True)])
 else:
  meta_grid(doc,m,theme,width,headers,3 if wide or len(headers)>7 else 2)
 if extras:
  heading(doc,'Supporting information',theme,True);meta_grid(doc,m,theme,width,[(x,label(x),True) for x in extras],2)
 # Narrative slots for relevant source record observations: not obligations.
 narrative={
 'E02':'Delivery confirmation / remarks','E03':'Shipment and handling remarks','E05':'Inspector observations','E06':'Test methods and declarations','E07':'Nonconformance description','E08':'Technical rationale and review','E09':'Problem description and containment','E10':'Replacement / return notes','E12':'Payment / hold reason','E14':'Commissioning observations','E15':'Maintenance instructions','E16':'Reported fault and work instructions','E17':'Service findings','E19':'Substitution and attendance remarks','E21':'Performance review notes','E22':'Rebate calculation explanation','E23':'Failure description and investigation','E24':'Change rationale','E25':'Notice and requested response' }
 if p['template_id'] in narrative:note_block(doc,m,theme,narrative[p['template_id']],'observations',True,'record_narrative')
 if p['template_id']=='E11' and code=='A':table_name='Invoice lines'
 if p['template_id']=='E01' and code=='A':table_name='Order lines'
 schedule(doc,m,theme,width,t(table_name,lines,'lines'))
 if totals or p['template_id']=='E01':
  heading(doc,'Amounts summary',theme,True)
  fields=totals if totals else ['net_total','tax_total','gross_total']
  totals_box(doc,m,theme,width,[(x,p['template_id']=='E01') for x in fields])
 if p['template_id'] in ('E01','E11','E13'):note_block(doc,m,theme,'Commercial references and remarks','remarks',True,'record_narrative')
 note_block(doc,m,theme,'Supporting records / attachments','evidence_attachments',True,'record_narrative')
 meta_grid(doc,m,theme,width,[('record_status','Record status',True),('record_timestamp','Record timestamp',True)])
 if p['template_id']=='E11':sign(doc,m,theme,width,['Issuer'])
 elif p['template_id'] in {'E02','E03','E06','E15'}:sign(doc,m,theme,width,['Prepared / issued by'])
 else:sign(doc,m,theme,width,['Prepared by','Reviewed by'])
 return finish(doc,m)

def main():
 catalog=[]
 for p in PROFILES:
  default_theme='legal' if p['template_id'].startswith('G') and p['template_id'] not in {'G06','G07'} else 'quality' if p['template_id']=='G06' else 'letter' if p['template_id'].startswith('L') else 'schedule' if p['template_id'] in {'C01','C02','C04'} else 'corporate'
  catalog.append(make_contract(p,v('A','Standard profile',default_theme,'|'.join(p['required_sections']),[t(p['schedule']['name'],p['schedule']['columns'])],p['title']+' baseline profile',order='before' if default_theme=='schedule' else 'after')))
  for x in ALT.get(p['template_id'],[]):catalog.append(make_contract(p,x))
 for p in EVIDENCE:
  catalog.append(make_evidence(p))
  for alt in EALT.get(p['template_id'],[]):catalog.append(make_evidence(p,alt))
 (OUT/'template_catalog.json').write_text(json.dumps(catalog,indent=2,ensure_ascii=False)+'\n')
 # individual metadata sidecars co-located with the real document, so the engine never parses business rules from wording
 for m in catalog:
  (OUT/m['path']).with_suffix('.json').write_text(json.dumps(m,indent=2,ensure_ascii=False)+'\n')
 print('Contract layouts:',sum(x['category']=='contract' for x in catalog),'Evidence layouts:',sum(x['category']=='enterprise_evidence' for x in catalog),'Total:',len(catalog))
if __name__=='__main__':main()
