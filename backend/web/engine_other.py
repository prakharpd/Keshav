"""
The other search engines: the ddgs package, and Wikipedia as a last resort.
"""


import re
from datetime import datetime
from urllib.parse import quote_plus

import requests

from backend.web.engine_bing import TIMEOUT
from backend.web.hit import Hit, acceptable, clean_snippet
from backend.web.text import clean_ws

# the two quick ones first; "auto" asks everyone, which is slow
ENGINE_TRIES = ("yahoo,google", "google,yahoo", "yahoo,google,brave", "auto")
ENOUGH_SITES = 3


def from_ddgs(query: str) -> list[Hit]:
    """The `ddgs` package asks several engines. Any of them may come back empty or with links
    that lead nowhere, so it tries again until there are enough real sites."""
    from ddgs import DDGS

    best: list[Hit] = []
    for backend in ENGINE_TRIES:
        try:
            rows = DDGS(timeout=10).text(query, max_results=10, backend=backend) or []
        except Exception:
            rows = []
        hits = [Hit(clean_ws(row.get("title") or ""), row.get("href") or "", clean_snippet(row.get("body") or ""), "ddgs")
                for row in rows]
        hits = [hit for hit in hits if hit.title and acceptable(hit.url)]
        if len(hits) > len(best):
            best = hits
        if len({hit.host for hit in best}) >= ENOUGH_SITES:
            break
    return best


def from_news(topic: str) -> list[Hit]:
    """This month's news stories, best match first. Each snippet starts with its date."""
    from ddgs import DDGS

    try:
        rows = DDGS(timeout=10).news(topic, max_results=12, timelimit="m") or []
    except Exception:
        return []
    hits = []
    for row in rows:
        if row.get("url") and row.get("title"):
            body = f"{said_date(row.get('date'))}: {clean_snippet(row.get('body') or '')}"
            hits.append(Hit(clean_ws(row["title"]), row["url"], body, "news"))
    return hits


def said_date(text):
    """"2026-12-23T08:00:00+00:00" -> "23 December 2026"."""
    try:
        return datetime.fromisoformat(text).strftime("%d %B %Y")
    except (TypeError, ValueError):
        return "recently"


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
