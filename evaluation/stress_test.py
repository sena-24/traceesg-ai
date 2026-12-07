"""Stress test: 1,000-question questionnaire + large multi-sheet workbook on top of the sample dataset.
Usage: python evaluation/stress_test.py -> prints timings/counts, writes evaluation/stress_results.json"""
import json
import os
import random
import shutil
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp()
os.environ.update(DATABASE_URL=f"sqlite:///{tmp}/s.db", UPLOAD_DIR=f"{tmp}/up", SCRAPE_DELAY_SECONDS="0")
sys.path.insert(0, os.path.join(ROOT, "backend"))
from openpyxl import Workbook  # noqa: E402
from app.main import app  # noqa: E402,F401
from app.api.routes import save_upload  # noqa: E402
from app.agents.graph import run_workflow  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.models import *  # noqa: E402,F403
from app.questionnaire import parse_questions  # noqa: E402

SAMPLE = os.path.join(ROOT, "backend", "sample_data")
random.seed(7)
FILL = ["Describe your supplier code of conduct.", "How is climate risk governed at board level?", "List all certifications held by the company.",
        "What is the community investment budget for the year?", "Explain the grievance redressal mechanism for workers."]
wb = Workbook(); ws = wb.active; ws.append(["Ref", "Question", "Answer"])
base = [r[1] for r in __import__("openpyxl").load_workbook(os.path.join(SAMPLE, "ESG_Questionnaire.xlsx")).active.iter_rows(min_row=2, values_only=True)]
for i in range(1000):
    ws.append([f"Q{i+1}", (random.choice(base) if i % 3 else random.choice(FILL)) + f" (item {i+1})"])
qpath = os.path.join(tmp, "big_questionnaire.xlsx"); wb.save(qpath)
big = Workbook(); first = True
for s in range(20):
    sh = big.active if first else big.create_sheet(); first = False; sh.title = f"Site{s+1}"
    sh.append(["Facility", "Metric", "Unit", "FY2023-24"])
    for r in range(500):
        sh.append([f"Plant {s+1}", random.choice(["Energy consumption", "Water consumption", "Waste generated", "Lost time injuries"]),
                   random.choice(["MWh", "kL", "tonnes", ""]), random.randint(10, 9000)])
bpath = os.path.join(tmp, "big_workbook.xlsx"); big.save(bpath)

db = SessionLocal()
org = Organization(name="Stress"); db.add(org); db.flush()
u = User(org_id=org.id, email="s@x.io", name="s", password_hash="x"); db.add(u); db.flush()
for f in os.listdir(SAMPLE):
    if f.endswith((".pdf", ".docx")) or f == "Acme_Energy_Water_Data.xlsx":
        save_upload(db, u, f, open(os.path.join(SAMPLE, f), "rb").read())
save_upload(db, u, "big_workbook.xlsx", open(bpath, "rb").read())
qn = Questionnaire(org_id=org.id, filename="big_questionnaire.xlsx", path=qpath); db.add(qn); db.flush()
for ref, t in parse_questions(qpath, "big_questionnaire.xlsx"):
    db.add(Question(questionnaire_id=qn.id, row_ref=ref, text=t))
run = WorkflowRun(org_id=org.id, objective="Stress test", config={}, state={"completed": []}); db.add(run); db.commit()
t0 = time.time(); run_workflow(run.id); secs = time.time() - t0
db.close(); db = SessionLocal(); run = db.get(WorkflowRun, run.id)
st = {k: v for k, v in db.query(Question.status, __import__("sqlalchemy").func.count()).group_by(Question.status)}
res = dict(workflow_status=run.status, seconds=round(secs, 1), questions=sum(st.values()), question_status=st, chunks=db.query(Chunk).count(),
           metrics=db.query(Metric).count(), conflicts=db.query(Conflict).count(), error=run.error)
print(json.dumps(res, indent=1)); json.dump(res, open(os.path.join(ROOT, "evaluation", "stress_results.json"), "w"), indent=1)
shutil.rmtree(tmp, ignore_errors=True)
