"""
Web search that actually returns results.

Order tried: any search service set up in .env (engine_api.py) → the `ddgs` package → Bing over plain HTTP (redirect links are
unwrapped) → the real browser on Bing → Wikipedia. The first engine whose
results match the question wins. If none match well, the least-bad set is
used. Every engine returns the same Hit.
"""

import time

from backend.web.engine_api import chosen_services
from backend.web.engine_bing import from_bing, from_browser_bing
from backend.web.engine_other import from_ddgs, from_wikipedia
from backend.web.hit import Hit, acceptable
from backend.web.search_rank import relevance, results_look_off_topic
from backend.web.text import clean_ws

CACHE_SECONDS = 600
_cache = {}

ENGINES = (("ddgs", from_ddgs), ("bing", from_bing), ("bing-browser", from_browser_bing), ("wikipedia", from_wikipedia))


def filter_hits(hits: list[Hit], limit: int, per_host: int = 2) -> list[Hit]:
    out: list[Hit] = []
    seen_urls: set[str] = set()
    count_by_host: dict[str, int] = {}
    for hit in hits:
        key = hit.url.split("#")[0].rstrip("/")
        if key in seen_urls or not acceptable(hit.url):
            continue
        host = hit.host
        if count_by_host.get(host, 0) >= per_host:
            continue
        seen_urls.add(key)
        count_by_host[host] = count_by_host.get(host, 0) + 1
        out.append(hit)
        if len(out) >= limit:
            break
    return out


def search(query: str, limit: int = 8) -> tuple[list[Hit], str]:
    """Returns (hits, note). `note` explains a failure in plain words, or is empty."""
    query = clean_ws(query)
    if not query:
        return [], "Empty search query."
    cached = _cache.get(query.lower())
    if cached and time.time() - cached[0] < CACHE_SECONDS:
        return cached[1][:limit], ""

    errors: list[str] = []
    fallback: list[Hit] = []
    fallback_score = -1.0
    for name, engine in chosen_services() + ENGINES:
        try:
            hits = filter_hits(engine(query), limit)
        except Exception as exc:  # one engine failing must never stop the others
            errors.append(f"{name}: {exc.__class__.__name__}")
            continue
        if not hits:
            errors.append(f"{name}: no results")
            continue
        if not results_look_off_topic(hits, query):
            _cache[query.lower()] = (time.time(), hits)
            return hits, ""
        score = max(relevance(hit, query) for hit in hits[:5])
        if score > fallback_score:
            fallback, fallback_score = hits, score
        errors.append(f"{name}: results did not match")
    if fallback:
        return fallback, ""
    return [], "No search engine returned results (" + "; ".join(errors) + ")."
