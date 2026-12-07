import os
import time
from conftest import SAMPLE, make_user


def up(client, auth, names):
    files = [("files", (n, open(os.path.join(SAMPLE, n), "rb"))) for n in names]
    return client.post("/api/documents", files=files, headers=auth)


def wait(client, auth, rid, want=("completed", "failed"), t=60):
    for _ in range(t * 5):
        s = client.get(f"/api/workflows/{rid}", headers=auth).json()
        if s["run"]["status"] in want:
            return s
        time.sleep(0.2)
    raise AssertionError("workflow timeout")


def test_auth_required_and_validation(client):
    assert client.get("/api/documents").status_code == 401
    assert client.post("/api/auth/register", json={"email": "bad", "password": "x", "name": "", "organization": ""}).status_code == 422
    assert client.post("/api/auth/login", json={"email": "no@one.io", "password": "password123"}).status_code == 401


def test_upload_rules(client, auth, tmp_path):
    assert client.post("/api/documents", files=[("files", ("x.exe", b"MZ"))], headers=auth).status_code == 415
    assert client.post("/api/documents", files=[("files", ("empty.pdf", b""))], headers=auth).status_code == 400
    assert client.get("/api/workflows", headers=auth).status_code == 200


def test_empty_org_workflow_fails_cleanly(client):
    h = make_user(client, 99)
    rid = client.post("/api/workflows", json={"objective": "Empty test"}, headers=h).json()["id"]
    s = wait(client, h, rid)
    assert s["run"]["status"] == "failed" and "Nothing to process" in s["run"]["error"]
    assert client.get("/api/dashboard", headers=h).json()["metrics"] == 0  # empty datasets handled


def test_full_pipeline_conflicts_resolution_and_isolation(client, auth):
    assert client.post("/api/demo/load", headers=auth).json()["loaded"] == 5
    d = up(client, auth, ["Acme_Emissions_Note.docx"]).json()
    assert d[0]["status"] == "duplicate"  # identical content is not independent evidence
    rid = client.post("/api/workflows", json={"objective": "Full ESG evidence run", "scope3_material": True}, headers=auth).json()["id"]
    s = wait(client, auth, rid)
    assert s["run"]["status"] == "completed", s["run"]["error"]
    ok = [e["agent"] for e in s["executions"] if e["status"] == "success"]
    assert len(ok) == 9 and not {"research", "web_search", "web_scraping"} & set(ok)  # planner correctly routed around the web agents
    assert all(e["duration_ms"] is not None for e in s["executions"])
    # conflicts
    cf = client.get("/api/conflicts", headers=auth).json()
    open_ = [c for c in cf if c["status"] == "open"]
    assert {c["kind"] for c in open_} == {"facility_discrepancy", "value_mismatch", "estimated_vs_actual"}
    assert any(c["status"] == "info" and c["kind"] == "unit_inconsistency" for c in cf)
    # questionnaire grounded & conflicts not silently resolved
    qn = client.get("/api/questionnaires", headers=auth).json()[0]
    qs = {q["text"][:25]: q for q in client.get(f"/api/questionnaires/{qn['id']}", headers=auth).json()["questions"]}
    q_water = next(v for k, v in qs.items() if k.startswith("Report your total water"))
    assert q_water["status"] == "needs_review" and q_water["answer_value"] is None
    assert all(q["source"] for q in qs.values() if q["status"] in ("answered", "needs_review") and q["answer"])
    # approving an unsupported answer is refused
    unans = next(v for v in qs.values() if v["status"] == "unanswered")
    assert client.post(f"/api/questions/{unans['id']}/decision", json={"action": "approve"}, headers=auth).status_code == 422
    # human resolution of the water conflict -> remap picks the approved value
    wc = next(c for c in open_ if c["metric_key"] == "water_consumption")
    pick = next(e for e in wc["evidence"] if e["norm_value"] == 82500)
    assert client.post(f"/api/conflicts/{wc['id']}/resolve", json={"metric_id": pick["metric_id"], "note": "PDF is audited"}, headers=auth).status_code == 200
    client.post(f"/api/questionnaires/{qn['id']}/remap", headers=auth)
    qs2 = {q["text"][:25]: q for q in client.get(f"/api/questionnaires/{qn['id']}", headers=auth).json()["questions"]}
    assert next(v for k, v in qs2.items() if k.startswith("Report your total water"))["answer_value"] == 82500
    # trace
    t = client.get(f"/api/metrics/{pick['metric_id']}/trace", headers=auth).json()
    assert t["document"]["filename"].endswith(".pdf") and t["approvals"] and t["evidence"]["text"]
    # compliance distinguishes missing vs non-compliant
    st = {(f["framework"], f["disclosure_id"]): f["status"] for f in client.get("/api/compliance", headers=auth).json()}
    assert st[("GHG_PROTOCOL", "GHG-S3")] == "missing_disclosure" and st[("GHG_PROTOCOL", "GHG-S2")] == "compliant"
    ev = client.post("/api/compliance/evaluate", json={"frameworks": ["GRI"], "scope3_material": False}, headers=auth)
    assert ev.status_code == 200
    assert {f["status"] for f in client.get("/api/compliance", headers=auth).json() if f["disclosure_id"] == "GRI 305-3"} == {"not_applicable"}
    # analytics / reports / audit
    an = client.get("/api/analytics", headers=auth).json()
    assert any(c["scope"] == "scope1" for c in an["calculations"]) and an["factor_version"].startswith("EF-")
    assert client.post("/api/reports", headers=auth).status_code == 200
    rep = client.get("/api/reports", headers=auth).json()
    assert {r["fmt"] for r in rep} >= {"html", "xlsx"}
    assert client.get(f"/api/reports/{rep[0]['id']}/download", headers=auth).status_code == 200
    assert any(a["action"] == "conflict_resolved" for a in client.get("/api/audit", headers=auth).json()["audit"])
    # org isolation
    other = make_user(client, 2)
    assert client.get("/api/documents", headers=other).json() == []
    assert client.get(f"/api/workflows/{rid}", headers=other).status_code == 404
    assert client.get(f"/api/metrics/{pick['metric_id']}/trace", headers=other).status_code == 404


def test_transient_failure_retries_and_recovers(client, auth):
    rid = client.post("/api/workflows", json={"objective": "Chaos transient", "inject_failure": {"agent": "calculation", "mode": "transient"}}, headers=auth).json()["id"]
    s = wait(client, auth, rid)
    assert s["run"]["status"] == "completed"
    calc = [e for e in s["executions"] if e["agent"] == "calculation"]
    assert [e["status"] for e in calc] == ["failed", "success"] and calc[0]["attempt"] == 1


def test_permanent_failure_then_resume_skips_completed_agents(client, auth):
    rid = client.post("/api/workflows", json={"objective": "Chaos permanent", "inject_failure": {"agent": "compliance", "mode": "permanent"}}, headers=auth).json()["id"]
    s = wait(client, auth, rid)
    assert s["run"]["status"] == "failed" and "compliance" in s["run"]["error"]
    before = {e["agent"] for e in s["executions"] if e["status"] == "success"}
    assert "compliance" not in before and "calculation" in before
    assert client.post(f"/api/workflows/{rid}/resume", headers=auth).status_code == 200
    s2 = wait(client, auth, rid)
    assert s2["run"]["status"] == "completed"
    ok = [e["agent"] for e in s2["executions"] if e["status"] == "success"]
    assert len(ok) == len(set(ok)) and "report" in ok  # nothing re-ran twice
    assert client.post(f"/api/workflows/{rid}/resume", headers=auth).status_code == 409


def test_malformed_document_does_not_crash_workflow(client):
    h = make_user(client, 50)
    client.post("/api/documents", files=[("files", ("broken.pdf", b"%PDF-1.4 garbage"))], headers=h)
    up(client, h, ["Acme_Emissions_Note.docx"])
    rid = client.post("/api/workflows", json={"objective": "Malformed doc test"}, headers=h).json()["id"]
    s = wait(client, h, rid)
    assert s["run"]["status"] == "completed"
    docs = {d["filename"]: d for d in client.get("/api/documents", headers=h).json()}
    assert docs["broken.pdf"]["status"] == "failed" and docs["broken.pdf"]["error"]
    assert docs["Acme_Emissions_Note.docx"]["status"] == "processed"


def test_calculation_vs_reported_mismatch_is_flagged(client):
    h = make_user(client, 60)
    from openpyxl import Workbook
    import io
    wb = Workbook()
    ws = wb.active
    ws.append(["Metric", "Unit", "FY2023-24"])
    ws.append(["Purchased electricity", "MWh", 1000])      # 710 tCO2e at the illustrative factor
    ws.append(["Scope 2 location-based emissions", "tCO2e", 900])  # reported is 27% higher
    b = io.BytesIO()
    wb.save(b)
    client.post("/api/documents", files=[("files", ("data.xlsx", b.getvalue()))], headers=h)
    rid = client.post("/api/workflows", json={"objective": "Calc mismatch"}, headers=h).json()["id"]
    assert wait(client, h, rid)["run"]["status"] == "completed"
    assert any(c["kind"] == "calculated_vs_reported" and c["status"] == "open" for c in client.get("/api/conflicts", headers=h).json())


def test_sse_stream(client, auth):
    rid = client.post("/api/workflows", json={"objective": "SSE test"}, headers=auth).json()["id"]
    wait(client, auth, rid)
    r = client.get(f"/api/workflows/{rid}/stream", params={"token": auth["Authorization"].split()[1]})
    assert r.status_code == 200 and "event: done" in r.text and "executions" in r.text
