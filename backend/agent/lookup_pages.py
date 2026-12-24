"""
The two steps every web flow shares: search, then open pages.
"""


from typing import Iterator

from backend.agent.common import Turn, browser_frame, thought, tool_call, tool_result
from backend.agent.source_book import SourceBook
from backend.agent.lookup_queries import rewrite_query
from backend.web.blocked import block_for, block_reason
from backend.web.hit import Hit
from backend.web.reader import Page, read_url
from backend.web.search import search
from backend.web.search_rank import rank_hits, results_look_off_topic
from backend.web.text import clip


def find_hits(turn: Turn, question: str, query: str) -> Iterator[dict]:
    """Search; if results look unrelated, rewrite the query once and search again.
    Returns (hits, query_used) through StopIteration.value."""
    yield thought(f"Searching the web for: {query}")
    yield tool_call("web_search", {"query": query})
    hits, note = search(query)
    if hits and results_look_off_topic(hits, query):
        better = rewrite_query(turn, question, query)
        if better:
            yield thought(f"Those results do not match. Trying: {better}")
            yield tool_call("web_search", {"query": better})
            retry, _ = search(better)
            if retry and not results_look_off_topic(retry, better):
                hits, query = retry, better
    hits = rank_hits(hits, query)
    if hits:
        listing = "\n".join(f"{i}. {clip(h.title, 70)} - {h.host}" for i, h in enumerate(hits[:6], 1))
        yield tool_result("web_search", listing)
    else:
        yield tool_result("web_search", note or "No results.")
    return hits, query


def read_pages(hits: list[Hit], book: SourceBook, want: int, tried: set[str], min_chars: int = 200) -> Iterator[dict]:
    """Open pages in order until `want` of them were read. Adds them to the book."""
    got = 0
    for hit in hits:
        if got >= want:
            break
        if hit.url in tried:
            continue
        tried.add(hit.url)
        if block_for(hit.host):
            book.blocked.append(hit.host)
            yield thought(f"Skipping {hit.host}: it {block_for(hit.host)}.")
            continue
        yield thought(f"Reading {hit.host}")
        yield tool_call("open_page", {"url": hit.url})
        page: Page = read_url(hit.url)
        frame = browser_frame() if page.via == "browser" else None
        if frame:
            yield frame
        if page.ok and len(page.text) >= min_chars:
            book.add(page.title or hit.title, page.url or hit.url, page.text, hit.snippet)
            yield tool_result("open_page", f"Read {len(page.text):,} characters from {hit.host}")
            got += 1
        else:
            if len(hit.snippet) > 40:  # the search summary may still hold the fact
                book.add(hit.title, hit.url, hit.snippet)
            why = page.error or "too little text on the page"
            reason = block_reason(page.error)
            if reason:
                book.blocked.append(hit.host)
                why = f"the site {reason}. I do not try to get past that"
            yield tool_result("open_page", f"Could not use {hit.host}: {why}")
    return got
