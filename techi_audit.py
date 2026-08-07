
import json
import re
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

BASE = "https://techi.com/"
ROBOTS_URL = urljoin(BASE, "robots.txt")
CACHE = Path(".techi_cache")
CACHE.mkdir(exist_ok=True)
USER_AGENT = "TechAboutAssessmentAudit/1.0 (polite metadata audit)"
TIMEOUT = 15
DELAY = 1.0

def cache_key(url):
    return CACHE / (re.sub(r"[^a-zA-Z0-9_.-]", "_", url) + ".txt")

def fetch(url, session, last_request):
    wait = DELAY - (time.monotonic() - last_request[0])
    if wait > 0:
        time.sleep(wait)
    path = cache_key(url)
    if path.exists():
        return path.read_text(encoding="utf-8", errors="replace"), last_request
    last_request[0] = time.monotonic()
    try:
        r = session.get(url, timeout=TIMEOUT)
        r.raise_for_status()
        text = r.text
        path.write_text(text, encoding="utf-8")
        return text, last_request
    except requests.RequestException as exc:
        print(f"Skipping {url}: {exc}")
        return None, last_request

def discover_urls(robots_text):
    sitemap_urls = re.findall(r"(?im)^sitemap:\s*(\S+)", robots_text or "")
    urls = []
    for sm in sitemap_urls:
        if sm.lower().endswith(".xml"):
            try:
                text = requests.get(sm, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT).text
                urls.extend(re.findall(r"<loc>\s*(https?://[^<]+)\s*</loc>", text))
            except requests.RequestException:
                pass
    return list(dict.fromkeys(urls))[:20]

def relative_date_to_iso(text, now=None):
    if not text:
        return ""
    now = now or datetime.now(timezone.utc)
    s = text.strip().lower()
    m = re.search(r"(?:updated|published)?\s*(\d+)\s+(day|days|hour|hours|week|weeks|month|months)\s+ago", s)
    if not m:
        return ""
    n = int(m.group(1))
    unit = m.group(2)
    if "hour" in unit:
        dt = now - timedelta(hours=n)
    elif "week" in unit:
        dt = now - timedelta(weeks=n)
    elif "month" in unit:
        dt = now - timedelta(days=30*n)
    else:
        dt = now - timedelta(days=n)
    return dt.date().isoformat()

def date_to_iso(text):
    if not text:
        return ""
    rel = relative_date_to_iso(text)
    if rel:
        return rel
    for fmt in ("%B %d, %Y", "%b %d, %Y", "%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text.strip(), fmt).date().isoformat()
        except ValueError:
            pass
    try:
        return parsedate_to_datetime(text.strip()).date().isoformat()
    except (TypeError, ValueError):
        return ""

def extract_metadata(url, html):
    soup = BeautifulSoup(html, "html.parser")
    title = ""
    title_tag = soup.find("meta", attrs={"property": "og:title"}) or soup.find("title")
    if title_tag:
        title = title_tag.get("content", "") if title_tag.name == "meta" else title_tag.get_text(" ", strip=True)

    canonical = soup.find("link", rel="canonical")
    canonical_url = canonical.get("href") if canonical else url
    slug = urlparse(canonical_url or url).path.strip("/").split("/")[-1]

    category = ""
    cat = soup.find("meta", attrs={"property": "article:section"})
    if cat:
        category = cat.get("content", "").strip()

    author = ""
    author_tag = soup.find("meta", attrs={"name": "author"})
    if author_tag:
        author = author_tag.get("content", "").strip()
    author = author.lstrip("@")

    date_text = ""
    date_meta = (
        soup.find("meta", attrs={"property": "article:published_time"})
        or soup.find("meta", attrs={"property": "article:modified_time"})
        or soup.find("time")
    )
    if date_meta:
        date_text = date_meta.get("datetime") or date_meta.get_text(" ", strip=True)

    return {
        "url": url,
        "slug": slug,
        "title": title,
        "category": category,
        "author_handle": author,
        "date_text": date_text,
        "date_iso": date_to_iso(date_text),
    }

def main():
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"})
    last = [0.0]
    robots_text, last = fetch(ROBOTS_URL, session, last)
    if not robots_text:
        print("Could not fetch robots.txt; no URLs will be guessed.")
        urls = []
    else:
        rp = RobotFileParser()
        rp.parse(robots_text.splitlines())
        urls = discover_urls(robots_text)

    rows = []
    for url in urls[:20]:
        if urlparse(url).netloc.lower() not in {"techi.com", "www.techi.com"}:
            continue
        if robots_text:
            rp = RobotFileParser()
            rp.parse(robots_text.splitlines())
            if not rp.can_fetch(USER_AGENT, url):
                print(f"Robots.txt disallows: {url}")
                continue
        html, last = fetch(url, session, last)
        if html:
            rows.append(extract_metadata(url, html))

    import csv
    with open("techi_articles.csv", "w", newline="", encoding="utf-8") as f:
        fields = ["url","slug","title","category","author_handle","date_text","date_iso"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"Articles written: {len(rows)}")

if __name__ == "__main__":
    main()
