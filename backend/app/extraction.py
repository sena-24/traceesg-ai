"""Universal extraction: parse files into located chunks, then extract normalised ESG metrics."""
import csv
import re
import shutil
from pypdf import PdfReader
from openpyxl import load_workbook
from docx import Document as Docx
from .catalog import CATALOG, BY_KEY, PRETTY, norm_unit

CTX = r"(?:fy\s?|(?:for|in|year|period|during|of)\s+|\()"
YEAR_RANGE = re.compile(r"(?:fy\s?)?(20\d{2})\s*[-–/]\s*(\d{2,4})", re.I)
YEAR_CTX = re.compile(CTX + r"(20\d{2})\b", re.I)
YEAR_CELL = re.compile(r"^\s*(?:fy\s?)?(20\d{2})(?:\s*[-–/]\s*(\d{2,4}))?\s*$", re.I)
UNIT_RE = (r"(ktco2e|tco2e|tco2|kgco2e|gj|tj|mwh|kwh|mj|kl|m3|kilolitres?|kiloliters?|litres?|liters?|km|"
           r"tonnes?|tons?|kg|%|percent|inr crore|crore|l|t)(?![a-z0-9])")
PAIR_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*\|?\s*" + UNIT_RE, re.I)
NUM_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)")
OCR_OK = bool(shutil.which("tesseract"))


def year_label(a, b=None):
    return f"{a}-{b[-2:]}" if b else a


def find_year(t):
    m = YEAR_RANGE.search(t)
    if m:
        return year_label(m.group(1), m.group(2))
    m = YEAR_CTX.search(t)
    return m.group(1) if m else None


def cell_year(s):
    m = YEAR_CELL.match(str(s or ""))
    return year_label(m.group(1), m.group(2)) if m else None


def prep(t):
    t = t.lower().replace("m³", "m3").replace("co₂", "co2")
    t = re.sub(r"\b(kt|t|kg)\s*co2e?\b", lambda m: m.group(1) + "co2e", t)
    t = re.sub(r"\b(?:tonnes?|tons?)\s*(?:of\s*)?co2e?\b", "tco2e", t)
    return t


def mask_years(t):
    t = YEAR_RANGE.sub(lambda m: " " * len(m.group()), t)
    return YEAR_CTX.sub(lambda m: " " * len(m.group()), t)


# ---------------------------------------------------------------- parsers
def ocr_image(img):
    import pytesseract
    return pytesseract.image_to_string(img)


def parse_pdf(path, warnings):
    chunks, ocr_used = [], False
    reader = PdfReader(path)
    for i, page in enumerate(reader.pages, 1):
        text = (page.extract_text() or "").strip()
        if len(text) < 20:  # likely scanned
            if OCR_OK:
                try:
                    import pypdfium2 as pdfium
                    img = pdfium.PdfDocument(path)[i - 1].render(scale=2.5).to_pil()
                    text, ocr_used = ocr_image(img), True
                    warnings.append(f"p.{i}: text recovered via OCR (lower confidence)")
                except Exception as e:  # noqa
                    warnings.append(f"p.{i}: OCR failed: {e}")
            else:
                warnings.append(f"p.{i}: scanned page but Tesseract is not installed - skipped")
        for line in text.splitlines():
            if len(line.strip()) > 3:
                chunks.append(dict(text=line.strip(), location=f"p.{i}", ocr=ocr_used))
    return chunks, ocr_used


def parse_docx(path, warnings):
    d, chunks = Docx(path), []
    for i, p in enumerate(d.paragraphs, 1):
        if len(p.text.strip()) > 3:
            chunks.append(dict(text=p.text.strip(), location=f"para {i}"))
    for ti, t in enumerate(d.tables, 1):
        for ri, row in enumerate(t.rows, 1):
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                chunks.append(dict(text=" | ".join(cells), location=f"table {ti} row {ri}"))
    return chunks


def fmt_num(v):
    return f"{v:,.2f}".rstrip("0").rstrip(".") if isinstance(v, float) else f"{v:,}"


def parse_xlsx(path, warnings):
    wbv, wbf = load_workbook(path, data_only=True), load_workbook(path, data_only=False)
    chunks = []
    for ws in wbv.worksheets:
        wf = wbf[ws.title]
        hidden = ws.sheet_state != "visible"
        tag = f"{ws.title}{' (hidden)' if hidden else ''}"
        if hidden:
            warnings.append(f"sheet '{ws.title}' is hidden - included and flagged")
        merged = {}
        for rng in ws.merged_cells.ranges:
            tl = ws.cell(rng.min_row, rng.min_col).value
            for r in range(rng.min_row, rng.max_row + 1):
                for c in range(rng.min_col, rng.max_col + 1):
                    merged[(r, c)] = tl

        def val(r, c):
            v = merged.get((r, c), ws.cell(r, c).value)
            if v is None and isinstance(wf.cell(r, c).value, str) and str(wf.cell(r, c).value).startswith("="):
                warnings.append(f"{tag}!{ws.cell(r, c).coordinate}: formula has no cached value (open/save in Excel)")
            return v

        grid = [[val(r, c) for c in range(1, ws.max_column + 1)] for r in range(1, ws.max_row + 1)]
        hdr_row = next((i for i, row in enumerate(grid) if any(cell_year(x) for x in row)), None)
        if hdr_row is not None:  # table with year columns
            hdr = grid[hdr_row]
            ycols = {j: cell_year(x) for j, x in enumerate(hdr) if cell_year(x)}
            names = [str(x or "").strip().lower() for x in hdr]
            find = lambda words: next((j for j, n in enumerate(names) if any(w in n for w in words)), None)  # noqa
            lab = find(["metric", "activity", "parameter", "indicator", "description", "particular"])
            uni, fac = find(["unit"]), find(["facility", "plant", "site", "location"])
            if lab is None:
                lab = next((j for j in range(len(hdr)) if j not in ycols and j != uni and j != fac), 0)
            for i in range(hdr_row + 1, len(grid)):
                row = grid[i]
                label = str(row[lab] or "").strip()
                if not label:
                    continue
                for j, y in ycols.items():
                    v = row[j] if j < len(row) else None
                    if isinstance(v, str):
                        try:
                            v = float(v.replace(",", ""))
                        except ValueError:
                            v = None
                    if not isinstance(v, (int, float)) or isinstance(v, bool):
                        continue
                    unit = str(row[uni]).strip() if uni is not None and row[uni] else ""
                    f = str(row[fac]).strip() if fac is not None and row[fac] else None
                    coord = ws.cell(i + 1, j + 1).coordinate
                    chunks.append(dict(text=f"{label} | {fmt_num(float(v) if v % 1 else int(v))} {unit}".strip(),
                                       location=f"{tag}!{coord}", facility=f, year=y))
        else:  # free-form sheet: one chunk per non-empty row
            for i, row in enumerate(grid, 1):
                cells = [fmt_num(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else str(x).strip()
                         for x in row if x not in (None, "")]
                if cells:
                    chunks.append(dict(text=" | ".join(cells), location=f"{tag}!A{i}"))
    return chunks


def parse_file(path, kind):
    warnings, ocr_used = [], False
    if kind == "pdf":
        chunks, ocr_used = parse_pdf(path, warnings)
    elif kind == "docx":
        chunks = parse_docx(path, warnings)
    elif kind == "xlsx":
        chunks = parse_xlsx(path, warnings)
    elif kind in ("txt", "web"):
        lines = open(path, encoding="utf-8", errors="ignore").read().splitlines()
        chunks = [dict(text=l.strip(), location=f"line {i}") for i, l in enumerate(lines, 1) if len(l.strip()) > 3]
    elif kind == "csv":
        with open(path, newline="", encoding="utf-8", errors="ignore") as f:
            chunks = [dict(text=" | ".join(c.strip() for c in row if c.strip()), location=f"row {i}")
                      for i, row in enumerate(csv.reader(f), 1) if any(c.strip() for c in row)]
    elif kind == "image":
        if not OCR_OK:
            raise RuntimeError("Image OCR requires Tesseract, which is not installed")
        from PIL import Image
        text, ocr_used = ocr_image(Image.open(path)), True
        chunks = [dict(text=l.strip(), location=f"ocr line {i}", ocr=True) for i, l in enumerate(text.splitlines(), 1) if len(l.strip()) > 3]
    else:
        raise ValueError(f"Unsupported file type: {kind}")
    if not chunks:
        raise ValueError("No readable content found (empty or malformed document)")
    return chunks, warnings, ocr_used


# ---------------------------------------------------------------- metric extraction
def best_key(low):
    best = None
    for order, c in enumerate(CATALOG):
        if any(x in low for x in c.get("excl", [])):
            continue
        for s in c["syn"]:
            p = low.find(s)
            if p >= 0 and (best is None or len(s) > best[0]):
                best = (len(s), c["key"], p + len(s))
    if not best:
        return None, 0
    key, end = best[1], best[2]
    if key == "scope2_emissions":  # qualifier anywhere in the line
        key = "scope2_market" if "market" in low else "scope2_location" if "location" in low else key
    return key, end


def extract_metrics(chunks):
    """Returns metric dicts, each with chunk_index pointing to its source chunk."""
    out, ctx_fac, ctx_year = [], None, None
    for idx, c in enumerate(chunks):
        t = c["text"]
        m = re.match(r"\s*(?:facility|plant|site)\s*:\s*([^|\d]{2,40})$", t, re.I)
        if m:
            name = m.group(1).strip()
            ctx_fac = None if name.lower() in ("company-wide", "company", "corporate", "group", "all facilities") else name
            continue
        m = re.search(r"reporting\s+(?:period|year)\s*:\s*(.+)", t, re.I)
        if m:
            ctx_year = find_year(m.group(1)) or cell_year(m.group(1)) or ctx_year
            continue
        low = prep(t)
        key, end = best_key(low)
        if not key:
            continue
        cat = BY_KEY[key]
        year = c.get("year") or find_year(low) or ctx_year
        rest = mask_years(low)[end:]
        value = unit = raw = None
        has_unit_col = any(u for u in cat["units"] if u)
        if has_unit_col:
            for pm in PAIR_RE.finditer(rest):
                u = norm_unit(pm.group(2))
                if u in cat["units"]:
                    raw, unit = pm.group(1), u
                    break
        else:
            nm = NUM_RE.search(rest)
            if nm:
                raw, unit = nm.group(1), ""
        if raw is None:
            continue
        try:
            value = float(raw.replace(",", ""))
        except ValueError:
            continue
        norm = value * cat["units"][unit]
        est = bool(re.search(r"\b(estimat|approx|extrapolat|projected)", low))
        conf = 0.6 + (0.15 if unit else 0.05) + (0.1 if year else 0) + (0.1 if any(low.find(s) >= 0 for s in cat["syn"][:1]) else 0.05)
        conf -= 0.15 if est else 0
        conf -= 0.2 if c.get("ocr") else 0
        out.append(dict(key=key, label=cat["label"], category=cat["cat"], raw_value=raw, value=value,
                        unit=PRETTY.get(unit, unit) if unit else cat["canon"], norm_value=norm, norm_unit=cat["canon"],
                        year=year, facility=c.get("facility") or ctx_fac, estimated=est,
                        confidence=round(max(0.2, min(conf, 0.99)), 2), location=c["location"], chunk_index=idx))
    return out
