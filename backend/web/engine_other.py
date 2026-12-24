"""
The other search engines: the ddgs package, and Wikipedia as a last resort.
"""


import re
import time
from urllib.parse import quote_plus

import requests

from backend.web.engine_bing import TIMEOUT
from backend.web.hit import Hit, clean_snippet
from backend.web.text import clean_ws


def from_ddgs(query: str) -> list[Hit]:
    """The `ddgs` package: tries several engines itself and works where plain HTTP gets blocked.
    It is flaky (sometimes 'No results' on the first call), so it gets a second try."""
    from ddgs import DDGS

    rows: list = []
    for backend in ("auto", "duckduckgo,brave,google,yahoo"):
        try:
            rows = DDGS(timeout=10).text(query, max_results=10, backend=backend) or []
        except Exception:
            rows = []
        if rows:
            break
        time.sleep(0.6)
    return [
        Hit(clean_ws(row.get("title") or ""), row.get("href") or "", clean_snippet(row.get("body") or ""), "ddgs")
        for row in rows
        if row.get("href") and row.get("title")
    ]


def from_wikipedia(query: str) -> list[Hit]:
    response = requests.get(
        "https://en.wikipedia.org/w/api.php",
        params={
            "action": "query", "list": "search", "srsearch": query,
            "srlimit": 5, "format": "json", "srprop": "snippet",
        },
        headers={"User-Agent": "KeshavDesktopAgent/2.0 (local research assistant)"},
        timeout=TIMEOUT,
    )
    if not response.ok:
        return []
    hits = []
    for row in (response.json().get("query") or {}).get("search") or []:
        title = row.get("title") or ""
        snippet = re.sub(r"<[^>]+>", "", row.get("snippet") or "")
        url = "https://en.wikipedia.org/wiki/" + quote_plus(title.replace(" ", "_"), safe="_")
        hits.append(Hit(title + " - Wikipedia", url, clean_ws(snippet), "wikipedia"))
    return hits
