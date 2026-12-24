"""Step 2: for one question, read pages from sites not used for it yet."""

from concurrent.futures import ThreadPoolExecutor

from backend.agent import events
from backend.research.academic import papers
from backend.research.plan import search_words
from backend.research.relevance import is_about
from backend.web.blocked import block_reason
from backend.web.reader import read_url
from backend.web.search import search
from backend.web.search_rank import rank_hits
from backend.web.sources import prefer_new_sites, site_key
from backend.web.text import host_of

SHORTEST = 500  # characters. Less than this is not a real page


def gather(turn, topic, question, book, tried, sites):
    """Yields progress. Returns the numbers of the pages added for this question."""
    words = search_words(question, topic)
    yield events.tool_call("web_search", {"query": words})
    hits, note = search(words)
    if not hits:
        yield events.tool_result("web_search", note)
        return []
    used = sites.setdefault(question, set())
    fresh = [hit for hit in prefer_new_sites(rank_hits(hits, words), used) if hit.url not in tried]
    wanted = fresh[:turn.limits.pages + 2]
    tried.update(hit.url for hit in wanted)
    with ThreadPoolExecutor(4) as pool:
        pages = list(pool.map(lambda hit: read_url(hit.url, use_browser=False), wanted))
    added = []
    for hit, page in zip(wanted, pages):
        if block_reason(page.error):
            book.blocked.append(hit.host)
        if page.ok and len(page.text) >= SHORTEST and is_about(topic, page.title, page.text):
            if len(added) < turn.limits.pages:
                added.append(book.add(page.title or hit.title, page.url, page.text))
                used.add(site_key(page.url))
    read = ", ".join(host_of(book.sources[n - 1].url) for n in added) or "no useful page"
    yield events.tool_result("web_search", f"Read: {read}")
    return added


def gather_papers(topic, book):
    """Page numbers of up to two research papers about the topic."""
    return [book.add(title, link, text) for title, link, text in papers(topic) if is_about(topic, title, text)]
