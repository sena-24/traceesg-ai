"""Web helpers: robots.txt-aware fetching with rate limiting and text extraction (no JS rendering)."""
import re
import time
from html.parser import HTMLParser
from urllib import robotparser
from urllib.parse import urlparse, parse_qs, unquote
import httpx

UA = "TraceESG-Bot/1.0 (+research; respects robots.txt)"


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        if tag in ("p", "li", "tr", "br", "h1", "h2", "h3", "div"):
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
        if tag in ("td", "th"):
            self.out.append(" | ")

    def handle_data(self, d):
        if not self.skip:
            self.out.append(d)


def html_to_text(html):
    p = _Text()
    p.feed(html)
    return "\n".join(re.sub(r"[ \t]+", " ", l).strip() for l in "".join(p.out).splitlines() if l.strip())


def allowed(url):
    u = urlparse(url)
    rp = robotparser.RobotFileParser()
    try:
        r = httpx.get(f"{u.scheme}://{u.netloc}/robots.txt", timeout=8, headers={"User-Agent": UA}, follow_redirects=True)
        if r.status_code >= 400:
            return True  # no robots.txt
        rp.parse(r.text.splitlines())
        return rp.can_fetch(UA, url)
    except httpx.HTTPError:
        return False  # cannot verify -> do not fetch


def fetch(url, delay):
    time.sleep(delay)
    r = httpx.get(url, timeout=15, headers={"User-Agent": UA}, follow_redirects=True)
    r.raise_for_status()
    return r.text


def ddg_search(query, n=3):
    r = httpx.get("https://html.duckduckgo.com/html/", params={"q": query}, timeout=10, headers={"User-Agent": UA})
    r.raise_for_status()
    urls = []
    for m in re.finditer(r'uddg=([^"&]+)', r.text):
        u = unquote(m.group(1))
        if u.startswith("http") and u not in urls:
            urls.append(u)
    return urls[:n]
