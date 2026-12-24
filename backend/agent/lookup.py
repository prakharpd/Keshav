"""
Quick web lookup: search, read the best pages, answer from them.

This is what a person does for a normal question. The same steps run for
every model, so even a tiny model gets real facts instead of guessing.
"""

from backend.agent.common import answer, browser_frame, done, thought, tool_call, tool_result
from backend.agent.grounded import answer_from_sources, finish, looks_insufficient
from backend.agent.lookup_offline import answer_offline
from backend.agent.lookup_pages import find_hits, read_pages
from backend.agent.lookup_queries import next_query
from backend.agent.source_book import SourceBook
from backend.web.blocked import CHECK_ADVICE, block_reason, blocked_note
from backend.web.reader import read_url
from backend.web.search import search
from backend.web.search_rank import rank_hits

NOT_FOUND_NOTE = "(I did not find the exact figure you asked for in the pages I read, so please double-check it.)"


def open_given_page(url, book, tried):
    """The user gave a web address. Returns the error text, or "" when the page was read."""
    yield thought(f"Opening {url}")
    yield tool_call("open_page", {"url": url})
    page = read_url(url)
    frame = browser_frame() if page.via == "browser" else None
    if frame:
        yield frame
    tried.add(url)
    if not page.ok:
        yield tool_result("open_page", f"Could not read it: {page.error}")
        return page.error
    book.add(page.title or url, page.url or url, page.text)
    yield tool_result("open_page", f"Read {len(page.text):,} characters")
    return ""


def second_hop(turn, text, query, book, tried):
    """The first answer may hold a name that leads to the missing fact. Returns a new answer or ""."""
    follow = next_query(turn, turn.message, text, query)
    if not follow:
        return ""
    yield thought(f"Still missing. Searching for: {follow}")
    yield tool_call("web_search", {"query": follow})
    found, _note = search(follow)
    fresh = [h for h in (rank_hits(found, follow) if found else []) if h.url not in tried]
    yield tool_result("web_search", f"{len(fresh)} new results")
    if not fresh:
        return ""
    yield from read_pages(fresh, book, 2, tried)
    return answer_from_sources(turn, turn.message, book, follow)


def run_lookup(turn, query, url=""):
    question = turn.message
    book, tried, hits = SourceBook(), set(), []

    if url:
        error = yield from open_given_page(url, book, tried)
        if error:
            yield answer(f"I could not open that page ({error})." + (" " + CHECK_ADVICE if block_reason(error) else ""))
            yield done()
            return
        ask = question if len(question.split()) > 3 else f"Summarize this page. {question}"
    else:
        hits, query = yield from find_hits(turn, question, query)
        ask = question
        if not hits:
            yield from answer_offline(turn)
            return
        first = 2 if turn.profile.tier == "small" else min(3, turn.profile.max_sources)
        yield from read_pages(hits, book, first, tried)

    if len(book) == 0:
        # No page could be read. The search summaries may still hold the answer.
        for hit in hits[: turn.profile.max_sources]:
            if hit.snippet:
                book.add(hit.title, hit.url, hit.snippet)
        if len(book) == 0:
            yield from answer_offline(turn, blocked_note(book.blocked))
            return
        yield thought("No page opened. Using the search summaries only.")

    yield thought("Writing the answer from what I read.")
    text = answer_from_sources(turn, ask, book, query)

    more = [h for h in hits if h.url not in tried]
    if looks_insufficient(text, question) and more:
        yield thought("The answer is not in those pages. Reading more.")
        yield from read_pages(more, book, max(turn.profile.max_sources - len(book), 2), tried)
        text = answer_from_sources(turn, ask, book, query)

    if looks_insufficient(text, question) and not url:
        text = (yield from second_hop(turn, text, query, book, tried)) or text

    says_missing = looks_insufficient(text) and len(text.strip()) >= 12
    if looks_insufficient(text, question) and not says_missing:
        text += "\n\n" + NOT_FOUND_NOTE
    yield answer(finish(text, book))
    yield done()
