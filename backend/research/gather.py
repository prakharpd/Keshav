"""
Step 2: browse until enough different websites have given facts. A site that
blocks or gives nothing is replaced by another one, and new search words are
tried until the number is reached.
"""

import os

from backend.agent import events
from backend.agent.stopping import wait_for
from backend.research.academic import papers
from backend.research.plan import search_words
from backend.research.relevance import is_about, subject_of
from backend.research.study import study_page
from backend.web.blocked import block_reason
from backend.web.reader import read_url
from backend.web.search import search
from backend.web.search_rank import rank_hits
from backend.web.sources import prefer_new_sites, site_key
from backend.web.text import host_of

SITES_WANTED = int(os.environ.get("RESEARCH_SITES", "10"))
SHOW_BROWSER = os.environ.get("SEARCH_SHOW_BROWSER", "1") != "0"
SHORTEST = 500  # characters. Less than this is not a real page
MOST_SEARCHES = 30  # the loop always ends, even for a subject hardly anyone wrote about
HITS_PER_SEARCH = 15
MORE_WORDS = ("wikipedia", "history", "biography", "facts", "explained", "overview", "full story",
              "timeline", "origin", "significance", "analysis", "research", "sources", "criticism",
              "controversy", "in depth", "guide", "encyclopedia", "university", "article")


def searches(topic, questions):
    """Different search words, the most direct first."""
    subject = subject_of(topic)
    words = [topic] + [search_words(question, topic) for question in questions]
    words += [f"{subject} {more}" for more in MORE_WORDS]
    return list(dict.fromkeys(words))[:MOST_SEARCHES]


def fresh_hits(words, tried, sites):
    """One untried page from each website not used yet, the better sites first."""
    hits, _note = search(words, limit=HITS_PER_SEARCH)
    chosen = {}
    for hit in prefer_new_sites(rank_hits(hits, words), sites):
        site = site_key(hit.url)
        if hit.url not in tried and site not in sites:
            chosen.setdefault(site, hit)
    return list(chosen.values())


def read_page_about(topic, hit, book):
    """The new page's number when it is readable and about the subject, else 0."""
    page = read_url(hit.url, use_browser=SHOW_BROWSER)
    if block_reason(page.error) or page.via == "skipped":
        book.blocked.append(hit.host)
    if not page.ok or len(page.text) < SHORTEST or not is_about(subject_of(topic), page.title, page.text):
        return 0
    before = len(book)
    number = book.add(page.title or hit.title, page.url, page.text)
    return number if len(book) > before else 0  # two links can end on the same page


def keep_if_useful(turn, topic, questions, book, number, notes, asked):
    """Takes notes from a page. A page that gives none is dropped again."""
    found = study_page(turn, topic, questions, book, number, asked)
    if not found:
        book.sources.pop()
    notes.extend(found)
    return bool(found)


def gather(turn, topic, questions, book, notes, asked):
    """Yields progress and fills the book and notes from SITES_WANTED websites."""
    tried, sites = set(), set()
    for words in searches(topic, questions):
        if len(sites) >= SITES_WANTED or turn.stop.is_set():
            return
        yield events.tool_call("web_search", {"query": words})
        read = []
        for hit in wait_for(turn.stop, lambda: fresh_hits(words, tried, sites)):
            if len(sites) >= SITES_WANTED or turn.stop.is_set():
                break
            tried.add(hit.url)
            yield events.thought(f"Opening {hit.host}")
            number = wait_for(turn.stop, lambda: read_page_about(topic, hit, book))
            if SHOW_BROWSER and events.browser_frame():
                yield events.browser_frame()
            if not number:
                continue
            url = book.sources[number - 1].url
            yield events.thought(f"Taking notes from {host_of(url)}")
            if keep_if_useful(turn, topic, questions, book, number, notes, asked):
                sites.add(site_key(url))
                read.append(host_of(url))
        found = ", ".join(read) or "no new useful website"
        yield events.tool_result("web_search", f"Read: {found}. {len(sites)} of {SITES_WANTED} websites.")


def gather_papers(turn, topic, questions, book, notes, asked):
    """Adds up to two research papers about the subject, if they give facts."""
    subject = subject_of(topic)
    for title, link, text in wait_for(turn.stop, lambda: papers(subject)):
        if is_about(subject, title, text) and not turn.stop.is_set():
            before = len(book)
            number = book.add(title, link, text)
            if len(book) > before:  # not a page that was already read
                keep_if_useful(turn, topic, questions, book, number, notes, asked)
