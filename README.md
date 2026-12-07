# TraceESG AI — evidence-traceable, multi-agent ESG intelligence

Built for the Impactree.ai *ESG Sustainability Intelligence Platform* assignment. A 12-agent LangGraph workflow reads ESG documents, extracts normalised metrics with source references, fills questionnaires **only from cited evidence**, calculates emissions **deterministically**, detects conflicts instead of silently choosing a value, maps compliance, and records a full audit trail.

> **Read this first — honest status.** Items marked ❌ / ⚠️ below are *not* done or *not verified*. Nothing here is presented as working unless it was run.

## What is implemented and tested

| Area | Status |
|---|---|
| 12 agents on LangGraph (I/O schemas, retries, timing, logs, resume, conditional routing) | ✅ tested |
| Extraction: PDF, scanned PDF/image via Tesseract OCR, Excel (merged cells, hidden sheets, year-column tables), Word, CSV, TXT | ✅ tested (OCR tested with Tesseract 5 on a generated scan) |
| Questionnaire parsing (no fixed columns) + grounded answering + manual approval | ✅ tested |
| Deterministic Scope 1 / 2 (location + market) / 3 (business travel only) + intensity KPIs | ✅ tested |
| Conflict engine: value, unit, period, estimated-vs-actual, facility sum, calculated-vs-reported + human resolution | ✅ tested |
| Compliance: BRSR, GRI, IFRS S1/S2, ESRS, GHG Protocol (JSON-configurable; not-applicable / missing / non-compliant / needs-review) | ✅ tested (mappings are **simplified**) |
| Web scraping: robots.txt respected, rate limit, URL + timestamp, secondary evidence | ✅ tested against a local server |
| Auth (JWT), org isolation, upload validation, audit log, approvals, SSE live updates | ✅ tested |
| 10-page UI + landing + auth, connected to the API | ✅ Playwright on desktop + mobile, no console errors |
| ⚠️ Web *search* (DuckDuckGo HTML) | best-effort, **not verified live** (sandbox had no internet) |
| ⚠️ PostgreSQL + Docker | config written, **not run** (no Docker in the build sandbox); all tests ran on SQLite |
| ❌ LLM integration | none: retrieval/answering is rule-based (synonym rules + BM25). Tokens and cost are therefore always 0 |
| ❌ Embeddings / pgvector | not implemented — "hybrid" = token-rule semantic mapping + BM25 keyword |
| ❌ Password recovery | not implemented |
| ❌ JavaScript-rendered pages, pagination | scraper reads static HTML only |
| ❌ Cloud deployment, demo video, public GitHub repo | for you to do (steps below) |

## Accuracy scores — read the caveat

`python evaluation/run_eval.py` runs the **real pipeline** on `backend/sample_data` (a small **synthetic** dataset: PDF, Excel with hidden sheet + merged cells, Word, scanned PDF, 16-question questionnaire) and scores it against `ground_truth.json`.

| Metric | Result |
|---|---|
| Extraction recall / precision (29 labelled metrics) | 100% / 100% |
| Questionnaire auto-fill accuracy (16 questions, incl. 3 that must stay unanswered) | 100% |
| Evidence coverage (answers with a resolvable source) | 100% |
| Validation pass rate (cited line contains the extracted value) | 100% |
| Planted-conflict detection recall / precision (4 conflicts) | 100% / 100% |
| Calculation accuracy (4 reference calculations) | 4/4 |

**These scores are a regression test, not a claim of real-world accuracy.** The dataset and labels were written by the same author as the extractor's rules, so 100% is expected. The brief asks for real or public documents: download 3–5 public sustainability reports / BRSR filings, hand-label ~20 values each in the same JSON format, and re-run the script. Expect real numbers to be lower; report whatever it prints. "Validation pass rate" is a citation-integrity check, not independent proof the value is correct.

**Stress test** (`python evaluation/stress_test.py`): 1,000-question questionnaire + 20-sheet × 500-row workbook + sample files → workflow completed in ~9 s on the build machine (10,038 evidence lines, 4,390 metrics, 1,000 questions processed: 254 answered / 294 needs review / 452 unanswered). It checks scale and stability, not accuracy.

## Automated tests (actual results from the build run)
- `pytest` (backend): **20 passed** — unit tests (units, extraction, malformed/empty files, formulas without cached values, calc maths), full API pipeline, conflict resolution, org isolation, duplicate upload, transient failure → retry → success, permanent failure → resume (completed agents not re-run), malformed document isolation, calc-vs-reported mismatch, web scraper robots.txt, SSE.
- `vitest`: 2 passed. `npm run build`: passes (TypeScript strict).
- Playwright: 3 passed, 1 skipped by design (desktop + mobile page sweep with zero console errors and no horizontal overflow; failure-injection + resume through the UI).

## Important data caveats
- **Emission factors in `backend/app/data/emission_factors.json` are illustrative defaults** (flagged in the UI and reports). Replace with official, current factors (CEA, IPCC, DEFRA…) before any real use.
- Framework mappings in `frameworks.json` are simplified demonstrations; validate against the standards.
- Market-based Scope 2 assumes residual mix = grid average when no supplier data exists (stated in the calculation note).
- Confidence is a transparent heuristic (unit found, period found, estimate flag, OCR penalty), not a calibrated probability.

## Tech stack
React 18 · TypeScript · Vite · Tailwind 3 · Framer Motion · Recharts · Lucide | FastAPI · Pydantic v2 · SQLAlchemy 2 · LangGraph · PyJWT | pypdf · pypdfium2 · openpyxl · python-docx · Tesseract (pytesseract) | SQLite (default) or PostgreSQL | pytest · vitest · Playwright | Docker.

## Run locally (step by step)

Prerequisites: Python 3.11+ (tested on 3.12), Node 20+ (tested on 22), optional Tesseract (`sudo apt install tesseract-ocr` / `brew install tesseract` / Windows installer) for scanned documents.

**Terminal 1 — backend**
```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp ../.env.example .env            # Windows: copy ..\.env.example .env   (then edit SECRET_KEY)
uvicorn app.main:app --reload --port 8000
```
Health check: http://localhost:8000/api/health · API docs: http://localhost:8000/docs

**Terminal 2 — frontend**
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 → Register → Dashboard → **Load synthetic sample data** → Agent Control → **Run workflow**.

### Demo script (matches the brief's video checklist)
1. Documents: upload files (progress bar) · 2. Agent Control: run a workflow, watch live agents/logs/timeline · 3. Questionnaire: auto-filled answers with sources and confidence, unanswered items, approve/reject · 4. Analytics: calculations with formulas and factor version · 5. Conflicts: compare sources, justify, approve · then **Re-map answers** · 6. Failure recovery: Agent Control → choose `compliance` + `permanent` → Run → workflow fails → **Resume from failure** (completed agents are not re-run); or choose `transient` to see an automatic retry heal · 7. Audit: workflow history, approvals, errors.

## Tests
```bash
cd backend && pytest                       # backend (SQLite temp DB)
cd frontend && npm test                    # vitest
# Playwright: start backend + `npm run dev`, then:
cd frontend && npx playwright install chromium && npm run e2e
python evaluation/run_eval.py              # accuracy on ground truth
python evaluation/stress_test.py           # scale test
```
`E2E_CHROMIUM=/path/to/chrome` can override the browser binary.

## Docker (not run by the author — verify)
```bash
cp .env.example .env     # set SECRET_KEY and POSTGRES_PASSWORD
docker compose up --build   # http://localhost:8000 (UI + API, PostgreSQL)
```
## Cloud deployment (Render example — to do)
Push to GitHub → Render → New Web Service → Docker → root `Dockerfile` → add a Render PostgreSQL and set `DATABASE_URL` (use the `postgresql+psycopg2://` form), `SECRET_KEY`, `CORS_ORIGINS=https://<your-app>.onrender.com`. Uploaded files live on local disk: attach a persistent disk or they are lost on redeploy.

## Layout
`backend/app` (agents, extraction, analysis=conflicts, calculation, compliance, questionnaire, reporting, api) · `backend/sample_data` (synthetic) · `backend/scripts/generate_samples.py` · `frontend/src/pages` · `evaluation/` · `docs/architecture.md`, `docs/schema.sql` (17 tables).

## Known limitations
Single worker process (workflows run in a background thread; one running workflow per org) · no DB migrations (tables auto-created) · agents stored in one file `agents/agents.py` · rule-based mapping covers the metric catalog only (19 metrics) · no rate limiting on auth endpoints · files stored on local disk.
