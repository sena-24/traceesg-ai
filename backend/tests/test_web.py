import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from conftest import make_user
from test_api import wait

PAGE = b"<html><body><script>var x=1</script><p>Total energy consumption: 1,000 GJ (FY2023-24)</p><p>Sustainability highlights of the year.</p></body></html>"


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/robots.txt":
            body = b"User-agent: *\nDisallow: /private/\n"
        elif self.path in ("/ok.html", "/private/x.html"):
            body = PAGE
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def test_scraper_respects_robots_and_tags_secondary_evidence(client):
    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    h = make_user(client, 70)
    rid = client.post("/api/workflows", json={"objective": "Web evidence test", "urls": [f"{base}/ok.html", f"{base}/private/x.html"]}, headers=h).json()["id"]
    s = wait(client, h, rid)
    assert s["run"]["status"] == "completed", s["run"]["error"]
    scr = next(e for e in s["executions"] if e["agent"] == "web_scraping")
    assert scr["output"]["fetched"] == 1 and scr["output"]["blocked"] == [f"{base}/private/x.html"]
    docs = client.get("/api/documents", headers=h).json()
    assert len(docs) == 1 and docs[0]["source_type"] == "secondary" and docs[0]["url"].endswith("/ok.html") and docs[0]["retrieved_at"]
    ms = client.get("/api/metrics", headers=h).json()
    assert ms[0]["key"] == "energy_consumption" and ms[0]["norm_value"] == 1000
    srv.shutdown()
