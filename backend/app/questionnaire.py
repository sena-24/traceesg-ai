"""Questionnaire parsing, semantic-ish mapping (synonym/token rules) and evidence-grounded answering.
Never generates an answer without a cited evidence record."""
import math
import re
from collections import Counter
from docx import Document as Docx
from openpyxl import load_workbook
from .analysis import consolidated
from .catalog import CATALOG
from .extraction import find_year
from .models import Question, Chunk

STOP = set("a an the of in on at by for to is are was were be been do does did you your we our us it its this that these those and or "
           "what which how many much please report provide share describe state list give tell whether any each per as with from "
           "during year reporting company organisation organization entity have has had".split())
EXPAND = {"ghg": ["emission", "carbon"], "co2": ["emission"], "committee": ["board"], "staff": ["employee"], "workforce": ["employee"]}


def tok(s):
    words = re.findall(r"[a-z0-9]+", s.lower())
    out = []
    for w in words:
        if w in STOP:
            continue
        if len(w) > 3 and w.endswith("s"):
            w = w[:-1]
        out.append(w)
    return out


# ---------------------------------------------------------------- parsing
def parse_questions(path, filename):
    ext = filename.lower().rsplit(".", 1)[-1]
    qs = []
    if ext == "xlsx":
        wb = load_workbook(path, data_only=True)
        for ws in wb.worksheets:
            hdr_col = None
            for row in ws.iter_rows(min_row=1, max_row=5):
                for c in row:
                    if isinstance(c.value, str) and "question" in c.value.lower() and len(c.value) < 40:
                        hdr_col = c.column
            counts = Counter()
            for row in ws.iter_rows():
                for c in row:
                    if isinstance(c.value, str) and len(c.value.strip()) >= 12:
                        counts[c.column] += 1
            col = hdr_col or (counts.most_common(1)[0][0] if counts else None)
            if not col:
                continue
            for r in range(1, ws.max_row + 1):
                v = ws.cell(r, col).value
                if isinstance(v, str) and len(v.strip()) >= 12 and not (hdr_col and v.strip().lower().startswith("question")):
                    qs.append((f"{ws.title}!{ws.cell(r, col).coordinate}", v.strip()))
    elif ext == "docx":
        d = Docx(path)
        items = [p.text.strip() for p in d.paragraphs] + [c.text.strip() for t in d.tables for row in t.rows for c in row.cells]
        qs = [(f"item {i}", t) for i, t in enumerate(items, 1) if len(t) >= 12 and ("?" in t or re.match(r"^\d+[.)]", t))]
    else:
        for i, line in enumerate(open(path, encoding="utf-8", errors="ignore").read().splitlines(), 1):
            if len(line.strip()) >= 12 and ("?" in line or re.match(r"^\d+[.)]", line.strip())):
                qs.append((f"line {i}", line.strip()))
    if not qs:
        raise ValueError("No questions could be detected in this file")
    seen, out = set(), []
    for ref, t in qs:
        if t not in seen:
            seen.add(t)
            out.append((ref, t))
    return out


# ---------------------------------------------------------------- mapping
def map_question(text):
    """Return (key, score) by requiring all tokens of a catalog synonym; the most specific synonym wins."""
    q = set(tok(text))
    low = text.lower()
    best = None
    for c in CATALOG:
        if any(x in low for x in c.get("excl", [])):
            continue
        for s in c["syn"]:
            st = set(tok(s))
            if st and st <= q and (best is None or len(st) > best[0]):
                best = (len(st), c["key"])
    if not best:
        return None, 0.0
    return best[1], min(1.0, 0.6 + 0.2 * best[0])


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.avg = sum(len(d) for d in docs) / max(len(docs), 1)
        self.df = Counter(t for d in docs for t in set(d))
        self.tf = [Counter(d) for d in docs]

    def score(self, q, i):
        s, n = 0.0, len(self.docs)
        for t in q:
            if t in self.tf[i]:
                idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                f = self.tf[i][t]
                s += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(self.docs[i]) / max(self.avg, 1)))
        return s


def text_evidence(chunks, bm, qtext):
    q = tok(qtext)
    for t in list(q):
        q += EXPAND.get(t, [])
    qset = set(tok(qtext))
    best = None
    for i, ch in enumerate(chunks):
        overlap = qset & set(bm.docs[i])
        if len(overlap) >= 2 and len(overlap) / max(len(qset), 1) >= 0.5:  # guard against weak matches
            s = bm.score(q, i)
            if best is None or s > best[0]:
                best = (s, ch, len(overlap) / len(qset))
    return best


def answer_questions(db, org_id, qid, run_id=None):
    qs = db.query(Question).filter(Question.questionnaire_id == qid).all()
    cons = consolidated(db, org_id)
    seen, chunks = set(), []
    for c in db.query(Chunk).filter_by(org_id=org_id).order_by(Chunk.id):
        if c.content_hash not in seen:  # duplicate evidence is not independent evidence
            seen.add(c.content_hash)
            chunks.append(c)
    bm = BM25([tok(c.text) for c in chunks])
    stats = dict(answered=0, needs_review=0, unanswered=0)
    for q in qs:
        if q.status in ("approved", "rejected"):
            continue
        q.run_id, q.metric_key = run_id, None
        q.answer = q.answer_value = q.unit = q.metric_id = q.chunk_id = q.note = None
        q.confidence = 0.0
        key, score = map_question(q.text)
        year = find_year(q.text)
        if key:
            q.metric_key = key
            ys = cons.get(key, {})
            keys_try = [key]
            if key == "scope2_emissions":
                keys_try = ["scope2_emissions", "scope2_location", "scope2_market"]
            infos = []
            for k in keys_try:
                ys = cons.get(k, {})
                if not ys:
                    continue
                y = year if year in ys else (None if year else max(ys, key=lambda z: str(z)))
                if year and year not in ys:
                    continue
                infos.append((k, y, ys[y]))
            if not infos:
                q.status, q.method = "unanswered", "numeric-evidence"
                q.note = f"Matched '{key}' but no extracted evidence" + (f" for {year}" if year else "") + ". Not answered to avoid unsupported claims."
            elif any(i["status"] == "conflict" for _, _, i in infos):
                k, y, i = next(x for x in infos if x[2]["status"] == "conflict")
                q.status, q.method, q.metric_id = "needs_review", "numeric-evidence", i["metric"].id
                q.chunk_id = i["metric"].chunk_id
                q.answer = "Conflicting evidence - no single value selected"
                q.note = "Open conflict for this metric/period. Resolve it in Conflict Resolution, then re-map."
            else:
                parts = [f"{i['value']:,.2f}".rstrip("0").rstrip(".") + ("" if i["unit"] == "count" else f" {i['unit']}") + f" ({y or 'period n/a'})"
                         + (f" [{k.replace('scope2_', '').replace('_emissions', '')}]" if len(infos) > 1 else "") for k, y, i in infos]
                k, y, i = infos[0]
                m = i["metric"]
                q.answer = "; ".join(parts)
                q.answer_value, q.unit, q.metric_id, q.chunk_id = i["value"], i["unit"], m.id, m.chunk_id
                q.method = "numeric-evidence"
                q.confidence = round(min(0.99, m.confidence * (0.7 + 0.3 * score) + (0.05 if i["status"] == "corroborated" else 0)), 2)
                q.status = "answered"
                q.note = f"Basis: {i['basis']}; verification: {i['status']}"
                if i["basis"] == "facility_sum":
                    q.note += " (sum of facility values; no reported company total)"
        else:
            hit = text_evidence(chunks, bm, q.text)
            if hit:
                s, ch, ov = hit
                q.answer = f'Evidence found (quoted, not interpreted): "{ch.text[:300]}"'
                q.chunk_id, q.method, q.status = ch.id, "text-evidence", "needs_review"
                q.confidence = round(min(0.5, 0.25 + ov * 0.25), 2)
                q.note = "Extractive text match only - human approval required."
            else:
                q.status, q.method, q.note = "unanswered", "none", "No supporting evidence found in the uploaded documents."
        stats["answered" if q.status == "answered" else q.status] = stats.get("answered" if q.status == "answered" else q.status, 0) + 1
    db.flush()
    return stats
