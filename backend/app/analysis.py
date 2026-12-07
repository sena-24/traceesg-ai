"""Consolidation, conflict detection, verification (deterministic - no LLM)."""
from collections import defaultdict
from .catalog import BY_KEY
from .models import Metric, Conflict, Chunk, Document, now

TOL_VALUE = 0.005      # 0.5 % tolerance for "same value"
TOL_FACILITY = 0.01    # 1 % tolerance for facility sum vs reported total


def rel(a, b):
    return abs(a - b) / max(abs(a), abs(b), 1e-12)


def active_metrics(db, org_id):
    return db.query(Metric).filter(Metric.org_id == org_id, Metric.verification_status != "rejected").all()


def consolidated(db, org_id):
    """key -> year -> {status,value,unit,metric_ids,basis,metric,sources}"""
    mets = active_metrics(db, org_id)
    open_c = {(c.metric_key, c.year) for c in db.query(Conflict).filter_by(org_id=org_id, status="open")}
    docs = {d.id: d for d in db.query(Document).filter_by(org_id=org_id)}
    groups = defaultdict(list)
    for m in mets:
        groups[(m.key, m.year)].append(m)
    out = defaultdict(dict)
    for (key, year), ms in groups.items():
        cat = BY_KEY[key]
        company = [m for m in ms if not m.facility]
        info = dict(unit=cat["canon"], metric_ids=[m.id for m in ms], value=None, metric=None, basis=None, sources=0)
        if (key, year) in open_c:
            info.update(status="conflict", metric=max(ms, key=lambda m: m.confidence))
        elif company:
            best = max(company, key=lambda m: (m.verification_status == "approved", m.confidence))
            srcs = {docs[m.document_id].sha256 for m in company if m.document_id in docs}
            info.update(status="approved" if best.verification_status == "approved" else "corroborated" if len(srcs) >= 2 else "single_source",
                        value=best.norm_value, metric=best, basis="reported_total", sources=len(srcs))
        elif cat["additive"]:
            per_fac = {}
            for m in ms:
                if m.facility not in per_fac or m.confidence > per_fac[m.facility].confidence:
                    per_fac[m.facility] = m
            info.update(status="single_source", value=sum(m.norm_value for m in per_fac.values()),
                        metric=max(per_fac.values(), key=lambda m: m.confidence), basis="facility_sum", sources=1)
        else:
            info.update(status="facility_only", metric=ms[0], basis="facility_only")
        out[key][year] = info
    return out


def _sig(key, year, fac, kind, ids):
    return f"{key}|{year}|{fac}|{kind}|{','.join(map(str, sorted(ids)))}"


def detect_conflicts(db, org_id):
    """Detect value/unit/period/estimate/facility conflicts. Never picks a value silently."""
    mets = active_metrics(db, org_id)
    found = {}

    def add(key, year, fac, kind, desc, ids, status="open"):
        found[_sig(key, year, fac, kind, ids)] = dict(metric_key=key, year=year, facility=fac, kind=kind,
                                                     description=desc, metric_ids=sorted(ids), status=status)

    groups = defaultdict(list)
    for m in mets:
        groups[(m.key, m.year, m.facility)].append(m)
    lbl = lambda m: f"{m.label}"  # noqa
    for (key, year, fac), ms in groups.items():
        if len(ms) < 2:
            continue
        clusters = []  # clusters of equal normalised values
        for m in ms:
            for cl in clusters:
                if rel(cl[0].norm_value, m.norm_value) <= TOL_VALUE:
                    cl.append(m)
                    break
            else:
                clusters.append([m])
        where = f"{year or 'period unknown'}" + (f", {fac}" if fac else "")
        if len(clusters) > 1:
            reps = [cl[0] for cl in clusters]
            kind = "estimated_vs_actual" if len({m.estimated for m in reps}) > 1 else "value_mismatch"
            vals = " vs ".join(f"{m.norm_value:,.2f} {m.norm_unit}{' (estimated)' if m.estimated else ''}" for m in reps)
            add(key, year, fac, kind, f"{lbl(ms[0])} ({where}): {vals}", [m.id for m in ms])
        elif len({m.unit for m in ms}) > 1:
            add(key, year, fac, "unit_inconsistency",
                f"{lbl(ms[0])} ({where}): same value reported in different units ({', '.join(sorted({m.unit for m in ms}))}); values agree after conversion",
                [m.id for m in ms], status="info")
    # facility sum vs reported total
    by_ky = defaultdict(list)
    for m in mets:
        by_ky[(m.key, m.year)].append(m)
    for (key, year), ms in by_ky.items():
        if not BY_KEY[key]["additive"] or year is None:
            continue
        tot = [m for m in ms if not m.facility]
        fac = [m for m in ms if m.facility]
        if not tot or not fac or len({m.norm_value for m in tot}) > 1:
            continue
        per = {}
        for m in fac:
            per.setdefault(m.facility, m)
        s = sum(m.norm_value for m in per.values())
        if rel(s, tot[0].norm_value) > TOL_FACILITY:
            add(key, year, None, "facility_discrepancy",
                f"{tot[0].label} ({year}): reported total {tot[0].norm_value:,.2f} {tot[0].norm_unit} vs sum of {len(per)} facilities {s:,.2f} "
                f"({rel(s, tot[0].norm_value) * 100:.1f}% difference)", [m.id for m in tot] + [m.id for m in per.values()])
    # undated vs dated values
    by_kf = defaultdict(list)
    for m in mets:
        by_kf[(m.key, m.facility)].append(m)
    for (key, fac), ms in by_kf.items():
        undated = [m for m in ms if m.year is None]
        dated = [m for m in ms if m.year]
        for u in undated:
            if dated and all(rel(u.norm_value, d.norm_value) > TOL_VALUE for d in dated):
                add(key, None, fac, "period_mismatch",
                    f"{u.label}: value {u.norm_value:,.2f} has no reporting period and matches none of the dated values",
                    [u.id] + [d.id for d in dated])
    existing = {c.signature: c for c in db.query(Conflict).filter_by(org_id=org_id)}
    for sig, c in existing.items():
        if c.status in ("open", "info") and sig not in found and c.kind != "calculated_vs_reported":
            db.delete(c)
    new = 0
    for sig, d in found.items():
        if sig not in existing:
            db.add(Conflict(org_id=org_id, signature=sig, **d))
            new += 1
    db.flush()
    return dict(detected=len(found), new=new)


def verify_metrics(db, org_id):
    """Citation integrity + corroboration status. Returns counts."""
    mets = db.query(Metric).filter(Metric.org_id == org_id, Metric.verification_status != "rejected").all()
    chunks = {c.id: c for c in db.query(Chunk).filter_by(org_id=org_id)}
    docs = {d.id: d for d in db.query(Document).filter_by(org_id=org_id)}
    conflict_keys = {(c.metric_key, c.year) for c in db.query(Conflict).filter_by(org_id=org_id, status="open")}
    groups = defaultdict(list)
    for m in mets:
        groups[(m.key, m.year, m.facility)].append(m)
    cit_ok = 0
    for m in mets:
        ch = chunks.get(m.chunk_id)
        m.citation_valid = bool(ch and docs.get(m.document_id) and m.raw_value and m.raw_value in ch.text.replace("\u00a0", " ").lower().replace("m³", "m3"))
        cit_ok += m.citation_valid
    for (key, year, fac), ms in groups.items():
        for m in ms:
            if m.verification_status == "approved":
                continue
            if (key, year) in conflict_keys:
                m.verification_status = "conflict"
            else:
                srcs = {docs[x.document_id].sha256 for x in ms if x.document_id in docs}
                m.verification_status = "corroborated" if len(srcs) >= 2 else "single_source"
    db.flush()
    st = defaultdict(int)
    for m in mets:
        st[m.verification_status] += 1
    return dict(metrics=len(mets), citation_valid=cit_ok, status_counts=dict(st))
