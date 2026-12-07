"""Report generation from stored records only (no invented content)."""
import html
import os
import uuid
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from .analysis import consolidated
from .calculation import FACTOR_VERSION
from .config import settings
from .models import (Calculation, Chunk, ComplianceFinding, Conflict, Document, Metric, Question, Questionnaire, Report, now)

e = html.escape


def generate(db, org_id, run_id=None, objective=""):
    os.makedirs(os.path.join(settings.upload_dir, "reports"), exist_ok=True)
    docs = {d.id: d for d in db.query(Document).filter_by(org_id=org_id)}
    cons = consolidated(db, org_id)
    calcs = db.query(Calculation).filter_by(org_id=org_id).all()
    conflicts = db.query(Conflict).filter_by(org_id=org_id).all()
    finds = db.query(ComplianceFinding).filter_by(org_id=org_id).all()
    qn = db.query(Questionnaire).filter_by(org_id=org_id).order_by(Questionnaire.id.desc()).first()
    qs = db.query(Question).filter_by(questionnaire_id=qn.id).all() if qn else []
    chunks = {c.id: c for c in db.query(Chunk).filter_by(org_id=org_id)}
    mets = {m.id: m for m in db.query(Metric).filter_by(org_id=org_id)}

    def src(mid=None, cid=None):
        m = mets.get(mid)
        c = chunks.get(cid or (m.chunk_id if m else None))
        d = docs.get(c.document_id) if c else None
        return f"{d.filename} - {c.location}" if d and c else "n/a"

    rows = ""
    for k in sorted(cons):
        for y in sorted(cons[k], key=str):
            i = cons[k][y]
            v = f"{i['value']:,.2f} {i['unit']}" if i["value"] is not None else "unresolved"
            rows += f"<tr><td>{e(i['metric'].label)}</td><td>{e(str(y))}</td><td>{e(v)}</td><td>{e(i['status'])}</td><td>{e(src(i['metric'].id))}</td></tr>"
    body = f"""<h1>ESG Evidence Report</h1><p>Objective: {e(objective or '-')}<br>Generated {now():%Y-%m-%d %H:%M} UTC | Run #{run_id or '-'} | Factor set {FACTOR_VERSION}</p>
<h2>Consolidated metrics</h2><table><tr><th>Metric</th><th>Period</th><th>Value</th><th>Status</th><th>Primary source</th></tr>{rows or '<tr><td colspan=5>No metrics extracted</td></tr>'}</table>
<h2>Open conflicts requiring human review</h2><ul>{''.join(f'<li><b>{e(c.kind)}</b>: {e(c.description)}</li>' for c in conflicts if c.status == 'open') or '<li>None</li>'}</ul>
<h2>Calculations (deterministic)</h2><table><tr><th>Calculation</th><th>Period</th><th>Result</th><th>Formula</th><th>Note</th></tr>{''.join(f'<tr><td>{e(c.name)}</td><td>{e(str(c.year))}</td><td>{c.result:,.2f} {e(c.unit)}</td><td>{e(c.formula)}</td><td>{e(c.note or "")}</td></tr>' for c in calcs) or '<tr><td colspan=5>No calculations</td></tr>'}</table>
<p><i>Emission factors are illustrative defaults ({FACTOR_VERSION}); replace with official factors before real reporting.</i></p>
<h2>Compliance findings</h2><table><tr><th>Framework</th><th>Disclosure</th><th>Status</th><th>Detail</th></tr>{''.join(f'<tr><td>{e(f.framework)}</td><td>{e(f.disclosure_id)} {e(f.title)}</td><td>{e(f.status)}</td><td>{e(f.detail)}</td></tr>' for f in finds) or '<tr><td colspan=4>Not evaluated</td></tr>'}</table>
<h2>Questionnaire answers</h2><table><tr><th>Question</th><th>Answer</th><th>Conf.</th><th>Status</th><th>Source</th></tr>{''.join(f'<tr><td>{e(q.text)}</td><td>{e(q.answer or "-")}</td><td>{q.confidence:.2f}</td><td>{e(q.status)}</td><td>{e(src(q.metric_id, q.chunk_id)) if (q.metric_id or q.chunk_id) else "-"}</td></tr>' for q in qs) or '<tr><td colspan=5>No questionnaire</td></tr>'}</table>"""
    page = ("<!doctype html><meta charset=utf-8><title>ESG Evidence Report</title><style>body{font:14px system-ui;max-width:1000px;margin:2rem auto;color:#1c2a24}"
            "table{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}td,th{border:1px solid #d5ddd8;padding:6px 8px;text-align:left;vertical-align:top}th{background:#e9f4ee}h1{color:#0f4c3a}</style>" + body)
    out = []
    p = os.path.join(settings.upload_dir, "reports", f"report_{uuid.uuid4().hex[:8]}.html")
    open(p, "w", encoding="utf-8").write(page)
    r = Report(org_id=org_id, run_id=run_id, title="ESG Evidence Report", fmt="html", path=p)
    db.add(r)
    out.append("html")
    if qs:
        wb = Workbook()
        ws = wb.active
        ws.title = "Questionnaire"
        ws.append(["Ref", "Question", "Answer", "Confidence", "Status", "Method", "Source", "Note"])
        for c in ws[1]:
            c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0F4C3A")
        for q in qs:
            ws.append([q.row_ref, q.text, q.answer, q.confidence, q.status, q.method,
                       src(q.metric_id, q.chunk_id) if (q.metric_id or q.chunk_id) else "", q.note])
        for col, w in zip("ABCDEFGH", (14, 60, 40, 11, 14, 16, 40, 50)):
            ws.column_dimensions[col].width = w
        p2 = os.path.join(settings.upload_dir, "reports", f"questionnaire_{uuid.uuid4().hex[:8]}.xlsx")
        wb.save(p2)
        db.add(Report(org_id=org_id, run_id=run_id, title="Filled questionnaire", fmt="xlsx", path=p2))
        out.append("xlsx")
    db.flush()
    return out
