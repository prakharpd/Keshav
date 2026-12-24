"""
Reading the useful text off a page, keeping the lines that match the question.
"""

import re
from urllib.parse import parse_qs, urlparse

from backend.browser.js_files import load_js
from backend.browser.junk_text import clean_visible_text

MAIN_TEXT_JS = load_js("main_text.js")
SEARCH_BOX_NAMES = ("q", "k", "query", "text", "search")
# words in a question that say nothing about the topic
FILLER = re.compile(
    r"\b(what|whats|what's|is|the|a|an|in|at|for|of|to|me|please|tell|about|latest"
    r"|today|now|current|weather|temp\w*|search|look|show|from|page)\b",
    re.I,
)


def query_tokens(text):
    stripped = FILLER.sub(" ", text or "")
    return re.findall(r"[A-Za-z]{3,}", stripped.lower())


def excerpt_relevant(excerpt, query):
    """True when the page text shares a real word with the question."""
    tokens = query_tokens(query)
    if not tokens:
        return True
    text = (excerpt or "").lower()
    return any(token in text for token in tokens)


def query_from_url(url):
    """What was searched for, taken from the address (?q=...)."""
    params = parse_qs(urlparse(url or "").query)
    for name in SEARCH_BOX_NAMES:
        values = params.get(name) or []
        if values and str(values[0]).strip():
            return str(values[0]).strip()[:80]
    return ""


def prefer_relevant_lines(text, query, limit=3000):
    """Keeps the lines that match the question. If none match, keeps everything."""
    lines = [line for line in (text or "").splitlines() if line.strip()]
    tokens = query_tokens(query)
    hits = [line for line in lines if any(token in line.lower() for token in tokens)]
    return "\n".join(hits or lines)[:limit]


def main_text(page):
    try:
        text = page.evaluate(MAIN_TEXT_JS)
        if text and str(text).strip():
            return str(text)
    except Exception:
        pass
    try:
        return page.inner_text("body") or ""
    except Exception:
        return ""


def read_relevant_page(page, query="", scrolls=3, limit=3000):
    """Skips ad blocks and scrolls down until the text matches the question."""
    query = query or query_from_url(getattr(page, "url", "") or "")
    chunks = []
    for attempt in range(scrolls + 1):
        cleaned = clean_visible_text(main_text(page), limit=4000)
        if cleaned:
            chunks.append(cleaned)
        found = prefer_relevant_lines("\n".join(chunks), query, limit)
        if not query or excerpt_relevant(found, query) or attempt >= scrolls:
            return found
        try:
            page.mouse.wheel(0, 1100)
            page.wait_for_timeout(280)
        except Exception:
            return found
    return ""
