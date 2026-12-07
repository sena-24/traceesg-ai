"""Configurable compliance mapping: distinguishes not-applicable / missing / non-compliant / needs-review."""
import json
import os
from .analysis import consolidated
from .models import ComplianceFinding, Metric

FRAMEWORKS = {k: v for k, v in json.load(open(os.path.join(os.path.dirname(__file__), "data", "frameworks.json"))).items() if not k.startswith("_")}


def evaluate(db, org_id, run_id=None, frameworks=None, scope3_material=False):
    cons = consolidated(db, org_id)
    db.query(ComplianceFinding).filter(ComplianceFinding.org_id == org_id,
                                       ComplianceFinding.framework.in_(frameworks or list(FRAMEWORKS))).delete(synchronize_session=False)
    n = 0
    for fw in (frameworks or list(FRAMEWORKS)):
        for d in FRAMEWORKS[fw]["disclosures"]:
            if d.get("applies_if") == "scope3_material" and not scope3_material:
                status, detail, ids = "not_applicable", "Scope 3 judged not material for this run (applicability check); not counted as a gap.", []
            else:
                present, conflict, ids = [], False, []
                for k in d["metrics"]:
                    ys = cons.get(k, {})
                    if ys:
                        present.append(k)
                        for i in ys.values():
                            ids += i["metric_ids"]
                            conflict = conflict or i["status"] == "conflict"
                strict = d.get("strict_all")
                if not present:
                    status, detail = "missing_disclosure", "No evidence found. This is a missing disclosure, not proof of non-compliance."
                elif strict and len(present) < len(d["metrics"]):
                    miss = [k for k in d["metrics"] if k not in present]
                    status, detail = "non_compliant", f"Requirement needs all of {d['metrics']}; evidence exists for {present} but not {miss}."
                elif conflict:
                    status, detail = "needs_review", "Evidence exists but conflicting values are unresolved."
                else:
                    status, detail = "compliant", f"Disclosed with evidence: {', '.join(present)}."
            db.add(ComplianceFinding(org_id=org_id, run_id=run_id, framework=fw, disclosure_id=d["id"], title=d["title"],
                                     status=status, detail=detail, metric_ids=sorted(set(ids))))
            n += 1
    db.flush()
    return dict(findings=n)
