import hashlib
import json
import os
import re
import shutil
import threading
import time
import uuid
from datetime import datetime
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session
from .. import compliance as comp
from ..agents.agents import AGENTS
from ..agents.graph import run_workflow
from ..analysis import consolidated, detect_conflicts, verify_metrics
from ..calculation import run_calculations, FACTOR_VERSION, FACTORS
from ..catalog import CATALOG
from ..config import settings
from ..database import get_db, SessionLocal
from ..models import *  # noqa
from ..questionnaire import parse_questions, answer_questions
from ..security import current_user, hash_pw, check_pw, make_token

r = APIRouter(prefix="/api")
KINDS = {"pdf": "pdf", "xlsx": "xlsx", "docx": "docx", "csv": "csv", "txt": "txt", "png": "image", "jpg": "image", "jpeg": "image"}
SAMPLE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "sample_data")


def dt(x):
    return x.isoformat() if x else None


def row(o, *cols):
    return {c: (dt(getattr(o, c)) if isinstance(getattr(o, c), datetime) else getattr(o, c)) for c in cols}


# ------------------------------------------------------------------ auth
class Reg(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=100)
    organization: str = Field(min_length=1, max_length=150)


class Login(BaseModel):
    email: EmailStr
    password: str


@r.post("/auth/register")
def register(b: Reg, db: Session = Depends(get_db)):
    if db.query(User).filter_by(email=b.email.lower()).first():
        raise HTTPException(409, "Email already registered")
    org = Organization(name=b.organization)
    db.add(org)
    db.flush()
    u = User(org_id=org.id, email=b.email.lower(), name=b.name, password_hash=hash_pw(b.password))
    db.add(u)
    db.flush()
    audit(db, org.id, u.email, "register", "user", u.id)
    db.commit()
    return {"token": make_token(u.id), "user": {"id": u.id, "name": u.name, "email": u.email, "organization": org.name}}


@r.post("/auth/login")
def login(b: Login, db: Session = Depends(get_db)):
    u = db.query(User).filter_by(email=b.email.lower()).first()
    if not u or not check_pw(b.password, u.password_hash):
        raise HTTPException(401, "Invalid email or password")
    org = db.get(Organization, u.org_id)
    return {"token": make_token(u.id), "user": {"id": u.id, "name": u.name, "email": u.email, "organization": org.name}}


@r.get("/auth/me")
def me(u: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"id": u.id, "name": u.name, "email": u.email, "organization": db.get(Organization, u.org_id).name}


@r.get("/public/stats")
def public_stats(db: Session = Depends(get_db)):  # real counts only
    return dict(documents=db.query(Document).count(), metrics=db.query(Metric).count(), workflow_runs=db.query(WorkflowRun).count(),
                agent_executions=db.query(AgentExecution).count(), conflicts_detected=db.query(Conflict).count(), agents=len(AGENTS))


# ------------------------------------------------------------------ documents
def save_upload(db, u, filename, data):
    safe = re.sub(r"[^A-Za-z0-9._ -]", "_", os.path.basename(filename))[:200] or "file"
    ext = safe.rsplit(".", 1)[-1].lower() if "." in safe else ""
    if ext not in KINDS:
        raise HTTPException(415, f"Unsupported file type .{ext}. Allowed: {', '.join(sorted(KINDS))}")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File exceeds {settings.max_upload_mb} MB")
    if not data:
        raise HTTPException(400, "Empty file")
    os.makedirs(settings.upload_dir, exist_ok=True)
    path = os.path.join(settings.upload_dir, f"{uuid.uuid4().hex}.{ext}")
    open(path, "wb").write(data)
    sha = hashlib.sha256(data).hexdigest()
    dup = db.query(Document).filter(Document.org_id == u.org_id, Document.sha256 == sha, Document.status != "duplicate").first()
    d = Document(org_id=u.org_id, filename=safe, path=path, kind=KINDS[ext], sha256=sha, size=len(data),
                 status="duplicate" if dup else "uploaded", error=f"Identical to document #{dup.id}; not counted as independent evidence" if dup else None)
    db.add(d)
    db.flush()
    audit(db, u.org_id, u.email, "upload", "document", d.id, safe)
    return d


@r.post("/documents")
async def upload_documents(files: list[UploadFile] = File(...), u: User = Depends(current_user), db: Session = Depends(get_db)):
    out = []
    for f in files:
        d = save_upload(db, u, f.filename or "file", await f.read())
        out.append(row(d, "id", "filename", "status", "kind"))
    db.commit()
    return out


def doc_dict(d, counts):
    x = row(d, "id", "filename", "kind", "status", "size", "warnings", "error", "source_type", "url", "ocr_used", "uploaded_at", "retrieved_at")
    x["metrics"] = counts.get(d.id, 0)
    return x


@r.get("/documents")
def list_documents(u: User = Depends(current_user), db: Session = Depends(get_db)):
    counts = dict(db.query(Metric.document_id, func.count()).filter_by(org_id=u.org_id).group_by(Metric.document_id).all())
    return [doc_dict(d, counts) for d in db.query(Document).filter_by(org_id=u.org_id).order_by(Document.id.desc())]


@r.get("/documents/{did}")
def get_document(did: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    d = db.query(Document).filter_by(id=did, org_id=u.org_id).first()
    if not d:
        raise HTTPException(404, "Document not found")
    ms = db.query(Metric).filter_by(document_id=did).order_by(Metric.id).all()
    ch = db.query(Chunk).filter_by(document_id=did).order_by(Chunk.id).limit(400).all()
    return dict(doc_dict(d, {did: len(ms)}), metric_rows=[metric_dict(m) for m in ms],
                preview=[dict(id=c.id, location=c.location, text=c.text) for c in ch])


@r.delete("/documents/{did}")
def delete_document(did: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    d = db.query(Document).filter_by(id=did, org_id=u.org_id).first()
    if not d:
        raise HTTPException(404, "Document not found")
    ids = [m.id for m in db.query(Metric.id).filter_by(document_id=did)]
    db.query(Question).filter(Question.metric_id.in_(ids)).update({Question.metric_id: None}, synchronize_session=False)
    cids = [c.id for c in db.query(Chunk.id).filter_by(document_id=did)]
    db.query(Question).filter(Question.chunk_id.in_(cids)).update({Question.chunk_id: None, Question.status: "pending"}, synchronize_session=False)
    db.query(Metric).filter_by(document_id=did).delete()
    db.query(Chunk).filter_by(document_id=did).delete()
    try:
        os.remove(d.path)
    except OSError:
        pass
    db.delete(d)
    audit(db, u.org_id, u.email, "delete", "document", did, d.filename)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ metrics / evidence
def metric_dict(m):
    return row(m, "id", "key", "label", "category", "raw_value", "value", "unit", "norm_value", "norm_unit", "year", "facility",
               "estimated", "confidence", "location", "verification_status", "citation_valid", "document_id", "chunk_id")


@r.get("/metrics")
def list_metrics(key: str | None = None, u: User = Depends(current_user), db: Session = Depends(get_db)):
    q = db.query(Metric, Document.filename).join(Document, Document.id == Metric.document_id).filter(Metric.org_id == u.org_id)
    if key:
        q = q.filter(Metric.key == key)
    return [dict(metric_dict(m), document=fn) for m, fn in q.order_by(Metric.key, Metric.year, Metric.id)]


@r.get("/metrics/{mid}/trace")
def trace(mid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    m = db.query(Metric).filter_by(id=mid, org_id=u.org_id).first()
    if not m:
        raise HTTPException(404, "Metric not found")
    d, c = db.get(Document, m.document_id), db.get(Chunk, m.chunk_id)
    qs = db.query(Question).filter((Question.metric_id == mid) | (Question.chunk_id == m.chunk_id)).all()
    cons = [x for x in db.query(Conflict).filter_by(org_id=u.org_id) if mid in (x.metric_ids or [])]
    ap = db.query(Approval).filter(Approval.org_id == u.org_id, Approval.entity_type == "metric", Approval.entity_id == mid).all()
    return dict(metric=metric_dict(m), document=row(d, "id", "filename", "kind", "source_type", "url", "retrieved_at", "ocr_used"),
                evidence=dict(location=c.location, text=c.text, duplicate_of=c.duplicate_of),
                questions=[row(q, "id", "text", "answer", "status", "confidence") for q in qs],
                conflicts=[row(x, "id", "kind", "status", "description") for x in cons],
                approvals=[row(a, "action", "actor", "note", "ts") for a in ap])


class Decision(BaseModel):
    action: str = Field(pattern="^(approve|reject)$")
    note: str = ""


@r.post("/metrics/{mid}/decision")
def decide_metric(mid: int, b: Decision, u: User = Depends(current_user), db: Session = Depends(get_db)):
    m = db.query(Metric).filter_by(id=mid, org_id=u.org_id).first()
    if not m:
        raise HTTPException(404, "Metric not found")
    m.verification_status = "approved" if b.action == "approve" else "rejected"
    db.add(Approval(org_id=u.org_id, entity_type="metric", entity_id=mid, action=b.action, actor=u.email, note=b.note))
    audit(db, u.org_id, u.email, b.action, "metric", mid, b.note)
    db.commit()
    return metric_dict(m)


# ------------------------------------------------------------------ questionnaires
def q_dict(q, chunks, docs, mets):
    x = row(q, "id", "row_ref", "text", "metric_key", "answer", "answer_value", "unit", "confidence", "status", "method", "note", "metric_id", "chunk_id")
    c = chunks.get(q.chunk_id)
    d = docs.get(c.document_id) if c else None
    x["source"] = dict(document=d.filename, location=c.location, text=c.text) if c and d else None
    return x


@r.post("/questionnaires")
async def upload_questionnaire(file: UploadFile = File(...), u: User = Depends(current_user), db: Session = Depends(get_db)):
    data = await file.read()
    name = re.sub(r"[^A-Za-z0-9._ -]", "_", os.path.basename(file.filename or "questionnaire"))
    ext = name.rsplit(".", 1)[-1].lower()
    if ext not in ("xlsx", "docx", "csv", "txt"):
        raise HTTPException(415, "Questionnaire must be .xlsx, .docx, .csv or .txt")
    os.makedirs(settings.upload_dir, exist_ok=True)
    path = os.path.join(settings.upload_dir, f"{uuid.uuid4().hex}.{ext}")
    open(path, "wb").write(data)
    try:
        qs = parse_questions(path, name)
    except Exception as e:
        os.remove(path)
        raise HTTPException(422, f"Could not parse questionnaire: {e}")
    qn = Questionnaire(org_id=u.org_id, filename=name, path=path)
    db.add(qn)
    db.flush()
    for ref, t in qs:
        db.add(Question(questionnaire_id=qn.id, row_ref=ref, text=t))
    audit(db, u.org_id, u.email, "upload", "questionnaire", qn.id, f"{name}: {len(qs)} questions")
    db.commit()
    return dict(id=qn.id, filename=name, questions=len(qs))


@r.get("/questionnaires")
def list_questionnaires(u: User = Depends(current_user), db: Session = Depends(get_db)):
    out = []
    for qn in db.query(Questionnaire).filter_by(org_id=u.org_id).order_by(Questionnaire.id.desc()):
        st = dict(db.query(Question.status, func.count()).filter_by(questionnaire_id=qn.id).group_by(Question.status).all())
        out.append(dict(id=qn.id, filename=qn.filename, created_at=dt(qn.created_at), total=sum(st.values()), status_counts=st))
    return out


@r.get("/questionnaires/{qid}")
def get_questionnaire(qid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    qn = db.query(Questionnaire).filter_by(id=qid, org_id=u.org_id).first()
    if not qn:
        raise HTTPException(404, "Questionnaire not found")
    chunks = {c.id: c for c in db.query(Chunk).filter_by(org_id=u.org_id)}
    docs = {d.id: d for d in db.query(Document).filter_by(org_id=u.org_id)}
    qs = db.query(Question).filter_by(questionnaire_id=qid).order_by(Question.id).all()
    return dict(id=qn.id, filename=qn.filename, questions=[q_dict(q, chunks, docs, None) for q in qs])


@r.post("/questionnaires/{qid}/remap")
def remap(qid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    if not db.query(Questionnaire).filter_by(id=qid, org_id=u.org_id).first():
        raise HTTPException(404, "Questionnaire not found")
    s = answer_questions(db, u.org_id, qid)
    audit(db, u.org_id, u.email, "remap", "questionnaire", qid, json.dumps(s))
    db.commit()
    return s


class QDecision(BaseModel):
    action: str = Field(pattern="^(approve|reject)$")
    note: str = ""
    answer: str | None = None


@r.post("/questions/{qid}/decision")
def decide_question(qid: int, b: QDecision, u: User = Depends(current_user), db: Session = Depends(get_db)):
    q = db.query(Question).join(Questionnaire).filter(Question.id == qid, Questionnaire.org_id == u.org_id).first()
    if not q:
        raise HTTPException(404, "Question not found")
    if b.action == "approve" and not (q.metric_id or q.chunk_id) and not b.answer:
        raise HTTPException(422, "Cannot approve an answer that has no evidence. Provide a manual answer with a note.")
    if b.answer:
        q.answer, q.method = b.answer, "manual"
    q.status = "approved" if b.action == "approve" else "rejected"
    db.add(Approval(org_id=u.org_id, entity_type="question", entity_id=qid, action=b.action, actor=u.email, note=b.note))
    audit(db, u.org_id, u.email, b.action, "question", qid, b.note)
    db.commit()
    return {"id": qid, "status": q.status}


# ------------------------------------------------------------------ workflows & agents
class WorkflowIn(BaseModel):
    objective: str = Field(min_length=3, max_length=500)
    urls: list[str] = []
    scope3_material: bool = False
    frameworks: list[str] | None = None
    company: str = ""
    questionnaire_id: int | None = None
    inject_failure: dict | None = None


def start(run_id):
    threading.Thread(target=run_workflow, args=(run_id,), daemon=True).start()


@r.post("/workflows")
def create_workflow(b: WorkflowIn, u: User = Depends(current_user), db: Session = Depends(get_db)):
    if db.query(WorkflowRun).filter_by(org_id=u.org_id, status="running").first():
        raise HTTPException(409, "Another workflow is already running")
    inj = b.inject_failure if b.inject_failure and b.inject_failure.get("agent") else None
    if inj and inj["agent"] not in [a.name for a in AGENTS]:
        raise HTTPException(422, "Unknown agent for failure injection")
    cfg = b.model_dump()
    cfg["inject_failure"] = inj
    run = WorkflowRun(org_id=u.org_id, objective=b.objective, config=cfg, state={"completed": []})
    db.add(run)
    db.flush()
    audit(db, u.org_id, u.email, "workflow_started", "workflow", run.id, b.objective[:200] + (" [chaos test]" if inj else ""))
    db.commit()
    start(run.id)
    return {"id": run.id, "status": "queued"}


@r.post("/workflows/{rid}/resume")
def resume(rid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    run = db.query(WorkflowRun).filter_by(id=rid, org_id=u.org_id).first()
    if not run:
        raise HTTPException(404, "Workflow not found")
    if run.status != "failed":
        raise HTTPException(409, "Only failed workflows can be resumed")
    cfg = dict(run.config or {})
    cfg["inject_failure"] = None  # the injected fault is cleared on resume
    run.config = cfg
    run.status = "queued"
    audit(db, u.org_id, u.email, "workflow_resumed", "workflow", rid, f"completed agents kept: {len((run.state or {}).get('completed', []))}")
    db.commit()
    start(rid)
    return {"id": rid, "status": "queued"}


def run_dict(run):
    x = row(run, "id", "objective", "status", "error", "started_at", "finished_at")
    x["completed"] = (run.state or {}).get("completed", [])
    x["chaos"] = (run.config or {}).get("inject_failure")
    return x


@r.get("/workflows")
def list_workflows(u: User = Depends(current_user), db: Session = Depends(get_db)):
    return [run_dict(x) for x in db.query(WorkflowRun).filter_by(org_id=u.org_id).order_by(WorkflowRun.id.desc()).limit(30)]


def snapshot(db, run, last_log=0):
    ex = db.query(AgentExecution).filter_by(run_id=run.id).order_by(AgentExecution.id).all()
    logs = db.query(AgentLog).filter(AgentLog.run_id == run.id, AgentLog.id > last_log).order_by(AgentLog.id).all()
    return dict(run=run_dict(run), executions=[row(e, "id", "agent", "attempt", "status", "duration_ms", "error", "output", "tokens", "cost_usd", "started_at") for e in ex],
                logs=[row(l, "id", "agent", "level", "message", "ts") for l in logs])


@r.get("/workflows/{rid}")
def get_workflow(rid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    run = db.query(WorkflowRun).filter_by(id=rid, org_id=u.org_id).first()
    if not run:
        raise HTTPException(404, "Workflow not found")
    return snapshot(db, run)


@r.get("/workflows/{rid}/stream")
def stream(rid: int, u: User = Depends(current_user)):
    def gen():
        last = 0
        while True:
            db = SessionLocal()
            try:
                run = db.query(WorkflowRun).filter_by(id=rid, org_id=u.org_id).first()
                if not run:
                    yield "event: error\ndata: {}\n\n"
                    return
                snap = snapshot(db, run, last)
                if snap["logs"]:
                    last = snap["logs"][-1]["id"]
                yield f"data: {json.dumps(snap, default=str)}\n\n"
                if run.status in ("completed", "failed"):
                    yield "event: done\ndata: {}\n\n"
                    return
            finally:
                db.close()
            time.sleep(0.8)
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@r.get("/agents")
def agents(u: User = Depends(current_user), db: Session = Depends(get_db)):
    stats = {a: dict(runs=n, fails=f, avg=avg) for a, n, f, avg in db.query(
        AgentExecution.agent, func.count(), func.count(AgentExecution.error),
        func.avg(AgentExecution.duration_ms)).group_by(AgentExecution.agent)}
    reg = {x.name: x for x in db.query(AgentRegistry)}
    out = []
    for i, a in enumerate(AGENTS):
        g = reg.get(a.name)
        s = stats.get(a.name, {})
        out.append(dict(name=a.name, position=i + 1, responsibility=a.responsibility, tools=a.tools, max_retries=a.max_retries,
                        input_schema=g.input_schema if g else None, output_schema=g.output_schema if g else None,
                        executions=s.get("runs", 0), failures=s.get("fails", 0), avg_ms=int(s["avg"]) if s.get("avg") else None))
    return out


# ------------------------------------------------------------------ conflicts
@r.get("/conflicts")
def list_conflicts(u: User = Depends(current_user), db: Session = Depends(get_db)):
    mets = {m.id: m for m in db.query(Metric).filter_by(org_id=u.org_id)}
    docs = {d.id: d.filename for d in db.query(Document).filter_by(org_id=u.org_id)}
    out = []
    for c in db.query(Conflict).filter_by(org_id=u.org_id).order_by(Conflict.status.desc(), Conflict.id.desc()):
        x = row(c, "id", "metric_key", "year", "facility", "kind", "description", "status", "resolution_metric_id", "resolved_by", "note", "created_at")
        x["evidence"] = [dict(metric_id=i, value=m.value, unit=m.unit, norm_value=m.norm_value, norm_unit=m.norm_unit, estimated=m.estimated,
                              facility=m.facility, year=m.year, location=m.location, document=docs.get(m.document_id), confidence=m.confidence,
                              status=m.verification_status) for i in (c.metric_ids or []) if (m := mets.get(i))]
        out.append(x)
    return out


class Resolve(BaseModel):
    metric_id: int | None = None
    note: str = Field(min_length=3)


@r.post("/conflicts/{cid}/resolve")
def resolve_conflict(cid: int, b: Resolve, u: User = Depends(current_user), db: Session = Depends(get_db)):
    c = db.query(Conflict).filter_by(id=cid, org_id=u.org_id).first()
    if not c:
        raise HTTPException(404, "Conflict not found")
    if c.status != "open":
        raise HTTPException(409, "Conflict is not open")
    if b.metric_id is not None:
        if b.metric_id not in (c.metric_ids or []):
            raise HTTPException(422, "Chosen metric is not part of this conflict")
        chosen = db.get(Metric, b.metric_id)
        chosen.verification_status = "approved"
        if c.kind in ("value_mismatch", "estimated_vs_actual", "period_mismatch"):
            for i in c.metric_ids:  # supersede competing values for the same metric/period/facility
                m = db.get(Metric, i)
                if m.id != chosen.id and m.key == chosen.key and m.year == chosen.year and m.facility == chosen.facility:
                    m.verification_status = "rejected"
        db.add(Approval(org_id=u.org_id, entity_type="metric", entity_id=chosen.id, action="approve", actor=u.email, note=f"conflict #{cid}: {b.note}"))
    c.status, c.resolution_metric_id, c.resolved_by, c.note, c.resolved_at = "resolved", b.metric_id, u.email, b.note, now()
    db.add(Approval(org_id=u.org_id, entity_type="conflict", entity_id=cid, action="resolve", actor=u.email, note=b.note))
    audit(db, u.org_id, u.email, "conflict_resolved", "conflict", cid, b.note)
    detect_conflicts(db, u.org_id)
    verify_metrics(db, u.org_id)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ compliance / analytics / dashboard
@r.get("/compliance/frameworks")
def frameworks():
    return [dict(id=k, name=v["name"], disclosures=len(v["disclosures"])) for k, v in comp.FRAMEWORKS.items()]


class Eval(BaseModel):
    frameworks: list[str] | None = None
    scope3_material: bool = False


@r.post("/compliance/evaluate")
def evaluate(b: Eval, u: User = Depends(current_user), db: Session = Depends(get_db)):
    for f in (b.frameworks or []):
        if f not in comp.FRAMEWORKS:
            raise HTTPException(422, f"Unknown framework {f}")
    n = comp.evaluate(db, u.org_id, None, b.frameworks, b.scope3_material)
    audit(db, u.org_id, u.email, "compliance_evaluated", "compliance", None, json.dumps(b.model_dump()))
    db.commit()
    return n


@r.get("/compliance")
def findings(u: User = Depends(current_user), db: Session = Depends(get_db)):
    return [row(f, "id", "framework", "disclosure_id", "title", "status", "detail", "metric_ids") for f in
            db.query(ComplianceFinding).filter_by(org_id=u.org_id).order_by(ComplianceFinding.framework, ComplianceFinding.id)]


@r.post("/calculations/run")
def recalc(u: User = Depends(current_user), db: Session = Depends(get_db)):
    res = run_calculations(db, u.org_id)
    audit(db, u.org_id, u.email, "calculations_run", "calculation", None, json.dumps(res)[:300])
    db.commit()
    return res


@r.get("/analytics")
def analytics(u: User = Depends(current_user), db: Session = Depends(get_db)):
    cons = consolidated(db, u.org_id)
    series = []
    for k, ys in cons.items():
        for y, i in ys.items():
            series.append(dict(key=k, label=i["metric"].label, category=i["metric"].category, year=y, value=i["value"], unit=i["unit"], status=i["status"], basis=i["basis"]))
    calcs = [row(c, "id", "name", "scope", "year", "result", "unit", "formula", "inputs", "factors", "method_version", "factor_version", "note")
             for c in db.query(Calculation).filter_by(org_id=u.org_id).order_by(Calculation.id)]
    return dict(series=series, calculations=calcs, factor_version=FACTOR_VERSION, factors=FACTORS)


@r.get("/dashboard")
def dashboard(u: User = Depends(current_user), db: Session = Depends(get_db)):
    o = u.org_id
    mets = db.query(Metric).filter(Metric.org_id == o, Metric.verification_status != "rejected").all()
    qs = db.query(Question).join(Questionnaire).filter(Questionnaire.org_id == o).all()
    answered = [q for q in qs if q.status in ("answered", "approved")]
    with_ev = [q for q in answered if q.metric_id or q.chunk_id]
    ver = [m for m in mets if m.verification_status in ("corroborated", "approved")]
    cf = dict(db.query(ComplianceFinding.status, func.count()).filter_by(org_id=o).group_by(ComplianceFinding.status).all())
    return dict(
        documents=db.query(Document).filter_by(org_id=o).count(), processed=db.query(Document).filter_by(org_id=o, status="processed").count(),
        metrics=len(mets), citation_valid=sum(1 for m in mets if m.citation_valid), questions=len(qs), answered=len(answered),
        questionnaire_completion=round(len(answered) / len(qs), 3) if qs else None,
        evidence_coverage=round(len(with_ev) / len(answered), 3) if answered else None,
        verification_rate=round(len(ver) / len(mets), 3) if mets else None,
        open_conflicts=db.query(Conflict).filter_by(org_id=o, status="open").count(), compliance=cf,
        recent=[row(a, "actor", "action", "entity", "detail", "ts") for a in db.query(AuditLog).filter_by(org_id=o).order_by(AuditLog.id.desc()).limit(8)])


# ------------------------------------------------------------------ reports / audit / demo
@r.post("/reports")
def make_report(u: User = Depends(current_user), db: Session = Depends(get_db)):
    from ..reporting import generate
    out = generate(db, u.org_id, None, "Manual report")
    audit(db, u.org_id, u.email, "report_generated", "report", None, ",".join(out))
    db.commit()
    return out


@r.get("/reports")
def list_reports(u: User = Depends(current_user), db: Session = Depends(get_db)):
    return [row(x, "id", "title", "fmt", "run_id", "created_at") for x in db.query(Report).filter_by(org_id=u.org_id).order_by(Report.id.desc())]


@r.get("/reports/{rid}/download")
def download_report(rid: int, u: User = Depends(current_user), db: Session = Depends(get_db)):
    x = db.query(Report).filter_by(id=rid, org_id=u.org_id).first()
    if not x or not os.path.exists(x.path):
        raise HTTPException(404, "Report not found")
    return FileResponse(x.path, filename=f"{x.title.replace(' ', '_')}_{x.id}.{x.fmt}")


@r.get("/audit")
def audit_view(u: User = Depends(current_user), db: Session = Depends(get_db)):
    o = u.org_id
    return dict(
        audit=[row(a, "id", "actor", "action", "entity", "entity_id", "detail", "ts") for a in db.query(AuditLog).filter_by(org_id=o).order_by(AuditLog.id.desc()).limit(200)],
        approvals=[row(a, "id", "entity_type", "entity_id", "action", "actor", "note", "ts") for a in db.query(Approval).filter_by(org_id=o).order_by(Approval.id.desc()).limit(200)],
        errors=[row(e, "id", "run_id", "agent", "attempt", "error", "started_at") for e in db.query(AgentExecution).join(WorkflowRun, WorkflowRun.id == AgentExecution.run_id)
                .filter(WorkflowRun.org_id == o, AgentExecution.status == "failed").order_by(AgentExecution.id.desc()).limit(100)],
        runs=[run_dict(x) for x in db.query(WorkflowRun).filter_by(org_id=o).order_by(WorkflowRun.id.desc()).limit(50)])


@r.post("/demo/load")
def load_demo(u: User = Depends(current_user), db: Session = Depends(get_db)):
    """Loads the bundled SYNTHETIC sample documents + questionnaire (see README: synthetic, not real company data)."""
    if not os.path.isdir(SAMPLE_DIR):
        raise HTTPException(404, "Sample data not found")
    n = 0
    for f in sorted(os.listdir(SAMPLE_DIR)):
        p = os.path.join(SAMPLE_DIR, f)
        if f.startswith("ESG_Questionnaire"):
            if not db.query(Questionnaire).filter_by(org_id=u.org_id, filename=f).first():
                qs = parse_questions(p, f)
                path = os.path.join(settings.upload_dir, f"{uuid.uuid4().hex}.xlsx")
                os.makedirs(settings.upload_dir, exist_ok=True)
                shutil.copy(p, path)
                qn = Questionnaire(org_id=u.org_id, filename=f, path=path)
                db.add(qn)
                db.flush()
                for ref, t in qs:
                    db.add(Question(questionnaire_id=qn.id, row_ref=ref, text=t))
                n += 1
        elif f.rsplit(".", 1)[-1] in KINDS and f != "ground_truth.json":
            if not db.query(Document).filter_by(org_id=u.org_id, filename=f).first():
                save_upload(db, u, f, open(p, "rb").read())
                n += 1
    audit(db, u.org_id, u.email, "demo_loaded", "system", None, f"{n} sample files")
    db.commit()
    return {"loaded": n}
