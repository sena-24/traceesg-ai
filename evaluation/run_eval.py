"""Runs the REAL pipeline on the sample dataset and scores it against ground_truth.json.
Usage (from repo root):  python evaluation/run_eval.py   -> prints scores, writes evaluation/results.json"""
import json
import os
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE = os.path.join(ROOT, "backend", "sample_data")
tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{tmp}/eval.db"
os.environ["UPLOAD_DIR"] = f"{tmp}/uploads"
os.environ["SCRAPE_DELAY_SECONDS"] = "0"
sys.path.insert(0, os.path.join(ROOT, "backend"))

from app.main import app  # noqa: E402,F401  (creates tables)
from app.api.routes import save_upload  # noqa: E402
from app.agents.graph import run_workflow  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import *  # noqa: E402,F403
from app.questionnaire import parse_questions  # noqa: E402


def close(a, b, tol=0.005):
    return a is not None and abs(a - b) <= tol * max(abs(b), 1e-9)


def main():
    gt = json.load(open(os.path.join(SAMPLE, "ground_truth.json")))
    db = SessionLocal()
    org = Organization(name="Eval")
    db.add(org)
    db.flush()
    u = User(org_id=org.id, email="eval@x.io", name="eval", password_hash="x")
    db.add(u)
    db.flush()
    for f in os.listdir(SAMPLE):
        p = os.path.join(SAMPLE, f)
        if f.startswith("ESG_Questionnaire"):
            qn = Questionnaire(org_id=org.id, filename=f, path=p)
            db.add(qn)
            db.flush()
            for ref, t in parse_questions(p, f):
                db.add(Question(questionnaire_id=qn.id, row_ref=ref, text=t))
        elif f != "ground_truth.json":
            save_upload(db, u, f, open(p, "rb").read())
    run = WorkflowRun(org_id=org.id, objective="Evaluation run", config={}, state={"completed": []})
    db.add(run)
    db.commit()
    t0 = time.time()
    run_workflow(run.id)
    secs = time.time() - t0
    db.close()
    db = SessionLocal()
    run = db.get(WorkflowRun, run.id)
    docs = {d.id: d.filename for d in db.query(Document)}
    mets = db.query(Metric).all()

    # 1. extraction accuracy (recall) + precision on ground-truth metrics
    hit = 0
    missed = []
    for g in gt["extraction"]:
        ok = any(docs[m.document_id] == g["doc"] and m.key == g["key"] and m.year == g["year"] and m.facility == g["facility"]
                 and close(m.norm_value, g["value"]) for m in mets)
        hit += ok
        if not ok:
            missed.append(g)
    truth = {(g["doc"], g["key"], g["year"], g["facility"]) for g in gt["extraction"]}
    extra = [m for m in mets if (docs[m.document_id], m.key, m.year, m.facility) not in truth]
    recall = hit / len(gt["extraction"])
    precision = (len(mets) - len(extra)) / len(mets) if mets else 0

    # 2. questionnaire auto-fill accuracy
    qs = {q.text: q for q in db.query(Question)}
    chunks = {c.id: c for c in db.query(Chunk)}
    qok, qbad = 0, []
    for g in gt["questions"]:
        q = qs.get(g["q"])
        good = bool(q) and q.status == g["status"]
        if good and "value" in g:
            good = close(q.answer_value, g["value"])
        if good and "evidence_contains" in g:
            good = bool(q.chunk_id) and g["evidence_contains"] in chunks[q.chunk_id].text
        qok += good
        if not good:
            qbad.append(dict(q=g["q"], expected=g["status"], got=q.status if q else None, answer=q.answer if q else None))
    autofill = qok / len(gt["questions"])

    # 3. evidence coverage: answered/review items that carry a resolvable source reference
    ans = [q for q in qs.values() if q.status in ("answered", "needs_review") and q.answer]
    cov = sum(1 for q in ans if q.chunk_id in chunks) / len(ans) if ans else 0

    # 4. validation pass rate: extracted metrics whose cited chunk contains the extracted raw value
    active = [m for m in mets if m.verification_status != "rejected"]
    vpr = sum(1 for m in active if m.citation_valid) / len(active) if active else 0

    # 5. conflict detection vs planted conflicts; 6. deterministic calculations
    found = [(c.metric_key, c.year, c.kind) for c in db.query(Conflict) if c.status == "open"]
    want = [(c["key"], c["year"], c["kind"]) for c in gt["conflicts"]]
    c_rec = sum(1 for w in want if w in found) / len(want)
    c_prec = sum(1 for f in found if f in want) / len(found) if found else 0
    calcs = {(c.name, c.year): c.result for c in db.query(Calculation)}
    cal_ok = sum(1 for c in gt["calculations"] if close(calcs.get((c["name"], c["year"])), c["value"], 0.001))

    res = dict(dataset="synthetic (backend/sample_data)", documents=len(docs), workflow_status=run.status, workflow_seconds=round(secs, 2),
               metrics_extracted=len(mets), extraction_recall=round(recall, 3), extraction_precision=round(precision, 3),
               autofill_accuracy=round(autofill, 3), evidence_coverage=round(cov, 3), validation_pass_rate=round(vpr, 3),
               conflict_recall=round(c_rec, 3), conflict_precision=round(c_prec, 3), calculation_accuracy=f"{cal_ok}/{len(gt['calculations'])}",
               missed_metrics=missed, unexpected_metrics=[(docs[m.document_id], m.key, m.year, m.facility, m.norm_value) for m in extra],
               autofill_errors=qbad, conflicts_found=found, note=gt["note"], ocr_available=shutil.which("tesseract") is not None)
    json.dump(res, open(os.path.join(ROOT, "evaluation", "results.json"), "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
