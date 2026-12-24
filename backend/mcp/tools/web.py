"""web_search and fetch_url tools for the free-form agent. They use the same search and
page reader as the lookup flow, so results are the same quality everywhere."""

from __future__ import annotations

from backend.web.reader import read_url
from backend.web.search_rank import rank_hits
from backend.web.search import search
from backend.web.text import clip

_TEXT_LIMIT = 3500


def web_search(query: str) -> str:
    if not query or not str(query).strip():
        return "Error: query is required"
    hits, note = search(str(query))
    if not hits:
        return note or "No results."
    hits = rank_hits(hits, str(query))[:6]
    lines = []
    for number, hit in enumerate(hits, start=1):
        lines.append(f"{number}. {clip(hit.title, 90)}\n   {hit.url}\n   {clip(hit.snippet, 200)}")
    return "Search results:\n" + "\n".join(lines)


def fetch_url(url: str) -> str:
    if not url or not str(url).strip():
        return "Error: url is required"
    page = read_url(str(url).strip(), use_browser=False)
    if not page.ok:
        return f"Error: {page.error or 'could not read the page'}"
    return f"Title: {page.title}\n{clip(page.text, _TEXT_LIMIT)}"
