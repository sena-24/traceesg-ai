"""The 12 agents. Each has a responsibility, I/O schemas, tools, and real execution logic."""
import hashlib
import os
import uuid
from urllib.parse import urlparse
from pydantic import BaseModel
from .base import Agent
from . import web
from .. import extraction, calculation, compliance, reporting
from ..analysis import consolidated, detect_conflicts, verify_metrics
from ..catalog import CATALOG
from ..config import settings
from ..models import Document, Chunk, Metric, Questionnaire, Question, now
from ..questionnaire import answer_questions


class Orchestrator(Agent):
    name, tools = "orchestrator", ["database"]
    responsibility = "Validates the objective and available inputs, owns the workflow lifecycle and decides whether it can start."

    class Output(BaseModel):
        summary: str = ""
        documents: int = 0
        questionnaires: int = 0
        urls: int = 0

    def execute(self, state, ctx):
        org, cfg = state["org_id"], state.get("config") or {}
        docs = ctx.db.query(Document).filter(Document.org_id == org, Document.status != "duplicate").count()
        qs = ctx.db.query(Questionnaire).filter_by(org_id=org).count()
        urls = len(cfg.get("urls") or [])
        if not (state.get("objective") or "").strip():
            raise ValueError("Objective is empty")
        if docs + qs + urls == 0:
            raise ValueError("Nothing to process: upload documents/questionnaire or provide URLs first")
        return dict(summary=f"{docs} documents, {qs} questionnaires, {urls} URLs queued", documents=docs, questionnaires=qs, urls=urls)


class Planner(Agent):
    name, tools = "planner", ["database"]
    responsibility = "Inspects the inputs and decides which agents are needed (e.g. web research only if URLs/queries exist)."

    class Output(BaseModel):
        summary: str = ""
        plan: dict = {}

    def execute(self, state, ctx):
        org, cfg = state["org_id"], state.get("config") or {}
        pending = ctx.db.query(Document).filter_by(org_id=org, status="uploaded").count()
        q = ctx.db.query(Questionnaire).filter_by(org_id=org)
        qid = cfg.get("questionnaire_id") or (q.order_by(Questionnaire.id.desc()).first().id if q.count() else None)
        plan = dict(use_web=bool(cfg.get("urls")), urls=cfg.get("urls") or [], pending_documents=pending, questionnaire_id=qid,
                    frameworks=cfg.get("frameworks") or list(compliance.FRAMEWORKS), scope3_material=bool(cfg.get("scope3_material")),
                    steps=["extract" if pending else "reuse extracted data"] + (["web"] if cfg.get("urls") else []) +
                          ["map", "verify"] + (["questionnaire"] if qid else []) + ["calculate", "comply", "report"])
        return dict(summary=f"Plan: {' -> '.join(plan['steps'])}", plan=plan)


class Research(Agent):
    name, tools = "research", ["database", "catalog"]
    responsibility = "Finds evidence gaps against the metric catalog and drafts targeted search queries."

    class Output(BaseModel):
        summary: str = ""
        gaps: list = []
        queries: list = []

    def execute(self, state, ctx):
        have = set(consolidated(ctx.db, state["org_id"]).keys())
        company = (state.get("config") or {}).get("company", "")
        gaps = [c["key"] for c in CATALOG if c["key"] not in have]
        queries = [f"{company} {c['label']} sustainability report".strip() for c in CATALOG if c["key"] in gaps][:6]
        return dict(summary=f"{len(gaps)} metric gaps; {len(queries)} queries drafted", gaps=gaps, queries=queries)


class WebSearch(Agent):
    name, tools = "web_search", ["duckduckgo-html", "url-validator"]
    responsibility = "Resolves candidate source URLs from user-provided URLs and (best effort) a web search for gap queries."
    max_retries = 1

    class Output(BaseModel):
        summary: str = ""
        plan: dict = {}
        candidates: list = []

    def execute(self, state, ctx):
        plan = dict(state.get("plan") or {})
        urls = [u for u in plan.get("urls", []) if urlparse(u).scheme in ("http", "https")]
        qs = (state.get("config") or {}).get("search_queries") or []
        for q in qs[:2]:
            try:
                urls += web.ddg_search(q)
            except Exception as e:  # noqa - search is best-effort
                ctx.log(f"Search failed for '{q}': {e}", "warn")
        urls = list(dict.fromkeys(urls))[:5]
        plan["urls"] = urls
        return dict(summary=f"{len(urls)} candidate URLs", plan=plan, candidates=urls)


class WebScraping(Agent):
    name, tools = "web_scraping", ["httpx", "robots.txt", "html-parser"]
    responsibility = "Fetches candidate pages respecting robots.txt and rate limits, stores text with URL and retrieval timestamp as secondary evidence."
    max_retries = 1

    class Output(BaseModel):
        summary: str = ""
        fetched: int = 0
        blocked: list = []
        failed: list = []

    def execute(self, state, ctx):
        fetched, blocked, failed = 0, [], []
        for url in (state.get("plan") or {}).get("urls", []):
            try:
                if not web.allowed(url):
                    blocked.append(url)
                    ctx.log(f"robots.txt disallows (or unverifiable): {url}", "warn")
                    continue
                text = web.html_to_text(web.fetch(url, settings.scrape_delay_seconds))
                if len(text) < 50:
                    failed.append(url)
                    ctx.log(f"No static text (JavaScript-only page?): {url}", "warn")
                    continue
                os.makedirs(settings.upload_dir, exist_ok=True)
                path = os.path.join(settings.upload_dir, f"{uuid.uuid4().hex}.txt")
                open(path, "w", encoding="utf-8").write(text)
                sha = hashlib.sha256(text.encode()).hexdigest()
                if ctx.db.query(Document).filter_by(org_id=state["org_id"], sha256=sha).first():
                    ctx.log(f"Duplicate content skipped: {url}")
                    continue
                ctx.db.add(Document(org_id=state["org_id"], filename=urlparse(url).netloc + urlparse(url).path[:60], path=path, kind="web",
                                    sha256=sha, size=len(text), url=url, retrieved_at=now(), source_type="secondary"))
                ctx.db.commit()
                fetched += 1
            except Exception as e:  # noqa
                failed.append(url)
                ctx.log(f"Fetch failed {url}: {type(e).__name__}: {e}", "warn")
        return dict(summary=f"{fetched} fetched, {len(blocked)} blocked, {len(failed)} failed", fetched=fetched, blocked=blocked, failed=failed)


class DocumentExtraction(Agent):
    name, tools = "document_extraction", ["pypdf", "openpyxl", "python-docx", "tesseract-ocr"]
    responsibility = "Parses PDF/Excel/Word/OCR documents into located evidence chunks and extracts normalised metrics with confidence."

    class Output(BaseModel):
        summary: str = ""
        processed: int = 0
        failed: int = 0
        metrics: int = 0

    def execute(self, state, ctx):
        db, org = ctx.db, state["org_id"]
        ok = bad = total = 0
        for doc in db.query(Document).filter_by(org_id=org, status="uploaded").all():
            try:
                chunks, warnings, ocr = extraction.parse_file(doc.path, doc.kind)
                rows = []
                for c in chunks:
                    ch = Chunk(document_id=doc.id, org_id=org, location=c["location"], text=c["text"],
                               content_hash=hashlib.sha1(c["text"].lower().encode()).hexdigest())
                    first = db.query(Chunk).filter_by(org_id=org, content_hash=ch.content_hash).first()
                    ch.duplicate_of = first.id if first else None
                    db.add(ch)
                    rows.append(ch)
                db.flush()
                for m in extraction.extract_metrics(chunks):
                    ch = rows[m.pop("chunk_index")]
                    db.add(Metric(org_id=org, document_id=doc.id, chunk_id=ch.id, **m))
                    total += 1
                doc.status, doc.warnings, doc.ocr_used, doc.error = "processed", warnings, ocr, None
                ok += 1
                ctx.log(f"{doc.filename}: {len(chunks)} chunks" + (f", {len(warnings)} warnings" if warnings else ""))
            except Exception as e:  # malformed documents must not crash the workflow
                db.rollback()
                doc = db.get(Document, doc.id)
                doc.status, doc.error = "failed", f"{type(e).__name__}: {e}"
                bad += 1
                ctx.log(f"{doc.filename} failed: {e}", "error")
            db.commit()
        return dict(summary=f"{ok} processed, {bad} failed, {total} metrics extracted", processed=ok, failed=bad, metrics=total)


class ESGMapping(Agent):
    name, tools = "esg_mapping", ["catalog", "unit-converter"]
    responsibility = "Normalises units to canonical ESG units, removes exact duplicates and tags metrics by E/S/G category."

    class Output(BaseModel):
        summary: str = ""
        metrics: int = 0
        duplicates_removed: int = 0
        duplicate_evidence_chunks: int = 0

    def execute(self, state, ctx):
        db, org = ctx.db, state["org_id"]
        seen, removed = {}, 0
        for m in db.query(Metric).filter(Metric.org_id == org, Metric.verification_status != "rejected").order_by(Metric.id):
            sig = (m.document_id, m.key, m.year, m.facility, m.norm_value)
            if sig in seen:
                m.verification_status = "rejected"
                removed += 1
            else:
                seen[sig] = m.id
        dups = db.query(Chunk).filter(Chunk.org_id == org, Chunk.duplicate_of.isnot(None)).count()
        db.commit()
        return dict(summary=f"{len(seen)} unique metrics; {removed} exact duplicates; {dups} duplicate evidence lines flagged",
                    metrics=len(seen), duplicates_removed=removed, duplicate_evidence_chunks=dups)


class Verification(Agent):
    name, tools = "verification", ["conflict-engine", "citation-checker"]
    responsibility = "Detects conflicts (value/unit/period/estimate/facility), checks citation integrity and corroboration. Never picks a value silently."

    class Output(BaseModel):
        summary: str = ""
        conflicts_detected: int = 0
        citation_valid: int = 0
        metrics: int = 0
        status_counts: dict = {}

    def execute(self, state, ctx):
        c = detect_conflicts(ctx.db, state["org_id"])
        v = verify_metrics(ctx.db, state["org_id"])
        ctx.db.commit()
        return dict(summary=f"{c['detected']} conflict records; citations valid {v['citation_valid']}/{v['metrics']}",
                    conflicts_detected=c["detected"], citation_valid=v["citation_valid"], metrics=v["metrics"], status_counts=v["status_counts"])


class RAG(Agent):
    name, tools = "rag", ["bm25", "synonym-mapper", "evidence-index"]
    responsibility = "Hybrid retrieval (token-rule semantic mapping + BM25 keyword) that answers questionnaire items only with cited evidence."

    class Output(BaseModel):
        summary: str = ""
        answered: int = 0
        needs_review: int = 0
        unanswered: int = 0

    def execute(self, state, ctx):
        qid = (state.get("plan") or {}).get("questionnaire_id")
        if not qid:
            return dict(summary="No questionnaire - nothing to answer")
        s = answer_questions(ctx.db, state["org_id"], qid, state["run_id"])
        ctx.db.commit()
        return dict(summary=f"{s.get('answered', 0)} answered, {s.get('needs_review', 0)} need review, {s.get('unanswered', 0)} unanswered",
                    answered=s.get("answered", 0), needs_review=s.get("needs_review", 0), unanswered=s.get("unanswered", 0))


class Calculation(Agent):
    name, tools = "calculation", ["calculation-engine", "emission-factors"]
    responsibility = "Deterministic Scope 1/2/3 and intensity calculations with versioned factors. No LLM arithmetic."

    class Output(BaseModel):
        summary: str = ""
        calculations: int = 0
        skipped: list = []
        new_mismatches: int = 0
        factor_version: str = ""

    def execute(self, state, ctx):
        r = calculation.run_calculations(ctx.db, state["org_id"], state["run_id"])
        ctx.db.commit()
        return dict(summary=f"{r['calculations']} calculations ({r['factor_version']}); {r['new_mismatches']} calc-vs-reported mismatches", **r)


class Compliance(Agent):
    name, tools = "compliance", ["framework-config"]
    responsibility = "Evaluates configurable framework mappings; separates not-applicable, missing disclosure, non-compliance and needs-review."

    class Output(BaseModel):
        summary: str = ""
        findings: int = 0

    def execute(self, state, ctx):
        p = state.get("plan") or {}
        r = compliance.evaluate(ctx.db, state["org_id"], state["run_id"], p.get("frameworks"), p.get("scope3_material", False))
        ctx.db.commit()
        return dict(summary=f"{r['findings']} disclosure findings", **r)


class ReportGeneration(Agent):
    name, tools = "report", ["html-report", "openpyxl"]
    responsibility = "Generates the ESG evidence report (HTML) and the filled questionnaire (XLSX) from stored records only."

    class Output(BaseModel):
        summary: str = ""
        reports: list = []

    def execute(self, state, ctx):
        r = reporting.generate(ctx.db, state["org_id"], state["run_id"], state.get("objective", ""))
        ctx.db.commit()
        return dict(summary=f"{len(r)} files generated", reports=r)


AGENTS = [Orchestrator(), Planner(), Research(), WebSearch(), WebScraping(), DocumentExtraction(), ESGMapping(),
          Verification(), RAG(), Calculation(), Compliance(), ReportGeneration()]
BY_NAME = {a.name: a for a in AGENTS}
