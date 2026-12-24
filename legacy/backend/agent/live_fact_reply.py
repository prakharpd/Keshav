"""
Live facts (news, office-holders, scores) from HTTP extracts, not model memory.

Canonical fetch first (RSS / Wikipedia). Browser scrape is fallback, and
the reply is only lines that share query tokens. Never Zhihu chrome,
never a model invention.
"""

from __future__ import annotations

import re
from html import unescape
from typing import Any, Iterator
from urllib.parse import quote

import requests

from backend.agent.browse_targets import bing_search_url
from backend.agent.image_reply import finish_answer
from backend.agent.need_web import is_news_query
from backend.mcp.mcp_server import dispatch
from backend.tools.browser_page_helpers import excerpt_relevant, page_excerpt
from backend.tools.browser_tool import browser_frame_event

_NEWS_PAGE = "https://www.bbc.com/news"
_BBC_RSS = "https://feeds.bbci.co.uk/news/rss.xml"
_WIKI_API = "https://en.wikipedia.org/w/api.php"
_UA = {"User-Agent": "KeshavDesktopAgent/1.0 (live-fact recipe)"}
_NO_FACT = "I could not find a live source that matches that question."

_OFFICE_RE = re.compile(
    r"\bwho(?:'s|\s+is)\s+(?:the\s+)?(.+?)\s*[.!?]*\s*$",
    re.IGNORECASE,
)
_OFFICE_TITLE_RE = re.compile(
    r"\b("
    r"prime\s+minister|president|chancellor|"
    r"chief\s+minister|\bpm\b|"
    r"king|queen"
    r")\b",
    re.IGNORECASE,
)
_EVENT_RE = re.compile(
    r"\b(who\s+won|what\s+happened|final\s+score|\bscore\b)\b",
    re.IGNORECASE,
)
_GENERIC_NEWS_TOKENS = frozenset({"news", "headline", "headlines", "breaking"})


def is_office_query(text: str) -> bool:
    message = (text or "").strip()
    if not message:
        return False
    match = _OFFICE_RE.search(message)
    blob = (match.group(1) if match else "") or message
    return bool(_OFFICE_TITLE_RE.search(blob))


def is_live_fact_query(text: str) -> bool:
    from backend.agent.weather_reply import is_weather_query

    message = (text or "").strip()
    if not message or is_weather_query(message):
        return False
    if is_news_query(message) or is_office_query(message):
        return True
    return bool(_EVENT_RE.search(message))


def office_query(text: str) -> str:
    match = _OFFICE_RE.search((text or "").strip())
    raw = match.group(1) if match else (text or "")
    cleaned = re.sub(r"\s+", " ", raw).strip(" .,:;!?")
    return cleaned[:80]


def fetch_headlines(limit: int = 6) -> list[str]:
    try:
        response = requests.get(_BBC_RSS, timeout=10, headers=_UA)
        response.raise_for_status()
    except Exception:
        return []
    items = re.findall(r"<item\b[^>]*>(.*?)</item>", response.text, re.I | re.S)
    titles: list[str] = []
    for item in items[:limit]:
        found = re.search(
            r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>",
            item,
            re.I | re.S,
        )
        if not found:
            continue
        title = unescape(found.group(1)).strip()
        if title:
            titles.append(title)
    return titles


def fetch_wikipedia_extract(query: str) -> dict[str, str] | None:
    if not (query or "").strip():
        return None
    try:
        search = requests.get(
            _WIKI_API,
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": 1,
                "format": "json",
            },
            timeout=10,
            headers=_UA,
        )
        search.raise_for_status()
        hits = ((search.json() or {}).get("query") or {}).get("search") or []
        title = (hits[0].get("title") if hits else "") or ""
        if not title:
            return None
        extract_r = requests.get(
            _WIKI_API,
            params={
                "action": "query",
                "prop": "extracts",
                "exintro": 1,
                "explaintext": 1,
                "titles": title,
                "redirects": 1,
                "format": "json",
            },
            timeout=10,
            headers=_UA,
        )
        extract_r.raise_for_status()
        pages = ((extract_r.json() or {}).get("query") or {}).get("pages") or {}
        page = next(iter(pages.values()), {}) or {}
        extract = (page.get("extract") or "").strip()
        if not extract:
            return None
        url = "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"))
        return {"title": title, "extract": extract[:900], "url": url}
    except Exception:
        return None


def format_news_reply(headlines: list[str]) -> str:
    lines = ["Latest headlines:"]
    for index, title in enumerate(headlines, 1):
        lines.append(f"{index}. {title}")
    return "\n".join(lines)


def headlines_match(headlines: list[str], query: str) -> bool:
    blob = "\n".join(headlines)
    tokens = [
        token
        for token in re.findall(r"[A-Za-z]{3,}", (query or "").lower())
        if token not in {"what", "whats", "the", "latest", "today", "now", "current"}
        and token not in _GENERIC_NEWS_TOKENS
    ]
    if not tokens:
        return bool(headlines)
    return excerpt_relevant(blob, " ".join(tokens))


def _open_page(url: str) -> Iterator[dict[str, Any]]:
    yield {"type": "tool_call", "name": "open_page", "args": {"url": url}}
    opened = dispatch("open_page", {"url": url}, approved=True)
    yield {"type": "tool_result", "name": "open_page", "result": (opened or "")[:800]}
    frame = browser_frame_event("open_page")
    if frame:
        yield frame


def _read_page() -> Iterator[dict[str, Any]]:
    yield {"type": "tool_call", "name": "read_page", "args": {}}
    page_text = dispatch("read_page", {}, approved=True)
    yield {
        "type": "tool_result",
        "name": "read_page",
        "result": (page_text or "")[:800],
        "_page": page_text or "",
    }
    frame = browser_frame_event("read_page")
    if frame:
        yield frame


def _reply_from_page(user_message: str) -> Iterator[dict[str, Any]]:
    page_text = ""
    for event in _read_page():
        if event.get("type") == "tool_result":
            page_text = event.pop("_page", "") or event.get("result") or ""
        yield event
    excerpt = page_excerpt([page_text])
    if excerpt and excerpt_relevant(excerpt, user_message):
        yield {"type": "answer", "text": finish_answer(excerpt)}
    else:
        yield {"type": "answer", "text": finish_answer(_NO_FACT)}
    yield {"type": "done"}


def iter_live_fact(user_message: str) -> Iterator[dict[str, Any]]:
    message = (user_message or "").strip()
    yield {"type": "thought", "text": "Looking up a live source for that."}

    if is_office_query(message):
        query = office_query(message)
        wiki = fetch_wikipedia_extract(query)
        url = (wiki or {}).get("url") or bing_search_url(query or message)
        yield from _open_page(url)
        extract = (wiki or {}).get("extract") or ""
        if extract and excerpt_relevant(extract, message):
            title = wiki.get("title") or query
            text = f"**{title}**\n{extract}"
            yield {"type": "answer", "text": finish_answer(text)}
            yield {"type": "done"}
            return
        yield from _reply_from_page(message)
        return

    if is_news_query(message):
        headlines = fetch_headlines()
        yield from _open_page(_NEWS_PAGE)
        if headlines and headlines_match(headlines, message):
            yield {"type": "answer", "text": finish_answer(format_news_reply(headlines))}
            yield {"type": "done"}
            return
        yield from _reply_from_page(message)
        return

    yield from _open_page(bing_search_url(message))
    yield from _reply_from_page(message)
