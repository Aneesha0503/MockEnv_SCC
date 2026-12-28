"""Reference safe rendering utility and sample PDF generator; requires reportlab.
Usage: python verification/render_reference.py --out /tmp/scc-preview
The application may import/render this or use equivalent with same field contracts.
"""
from pathlib import Path
from string import Template
from xml.sax.saxutils import escape
from email.message import EmailMessage
from email import policy
from io import BytesIO
import hashlib, json, argparse
ROOT=Path(__file__).resolve().parents[1]
def resolve(template_key, params, template_dir=ROOT/"templates"):
    if not template_key.replace("_","").isalnum():
        raise ValueError("Invalid template key")
    body=(Path(template_dir)/(template_key+".txt")).read_text(encoding="utf-8")
    tpl=Template(body)
    if not tpl.is_valid(): raise ValueError("Malformed placeholder in template")
    return tpl.substitute({k:str(v) for k,v in params.items()})
def render_pdf(content):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    out=BytesIO()
    styles=getSampleStyleSheet()
    story=[]
    for line in content.splitlines():
        if not line.strip():
            story.append(Spacer(1,6)); continue
        if line.startswith("## "): style=styles["Heading2"]; line=line[3:]
        elif line.startswith("# "): style=styles["Title"]; line=line[2:]
        else: style=styles["BodyText"]
        story.append(Paragraph(escape(line),style)); story.append(Spacer(1,4))
    def page(canvas, doc):
        canvas.setFillColor(colors.HexColor("#475569"))
        canvas.setFont("Helvetica",8)
        canvas.drawString(36,25,"KAW | SYNTHETIC BUSINESS RECORD - TEST ONLY")
        canvas.drawRightString(A4[0]-36,25,f"Page {doc.page}")
    doc=SimpleDocTemplate(out,pagesize=A4,leftMargin=42,rightMargin=42,topMargin=42,bottomMargin=42,
                          title="KAW synthetic document",author="Fictional Kaveri Auto Works",invariant=1)
    doc.build(story,onFirstPage=page,onLaterPages=page)
    return out.getvalue()
def render_email(body, sender, recipient, subject, attachment_bytes, attachment_filename, date_header, message_id):
    for val in (sender,recipient,subject,attachment_filename,date_header,message_id):
        if "\r" in val or "\n" in val: raise ValueError("Invalid mail header")
    msg=EmailMessage(policy=policy.SMTP)
    msg["From"]=sender; msg["To"]=recipient; msg["Subject"]=subject
    msg["Date"]=date_header; msg["Message-ID"]=message_id
    msg.set_content(body)
    msg.add_attachment(attachment_bytes,maintype="application",subtype="pdf",filename=attachment_filename)
    # Stable multipart boundary for reproducible bytes.
    msg.set_boundary("KAW-"+hashlib.sha256(message_id.encode()).hexdigest()[:32])
    return msg.as_bytes()
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--out",required=True); a=p.parse_args()
    out=Path(a.out); out.mkdir(parents=True,exist_ok=True)
    recipes=json.loads((ROOT/"fixtures/document_recipes.json").read_text())
    for r in recipes:
        data=render_pdf(resolve(r["template_key"],r["params"]))
        (out/(r["id"]+".pdf")).write_bytes(data)
    print(f"Rendered {len(recipes)} fixture PDFs in {out}")
