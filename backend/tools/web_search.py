"""
Search the web, read the best pages and keep the passages that answer.

One tool does the whole job, so a small model does not have to plan it.
Pages that show a bot check are skipped and another source is used.
"""

import os
import re
from concurrent.futures import ThreadPoolExecutor

from backend.tools.base import Result
from backend.tools.news import news_result
from backend.web.age import age_answer, age_line
from backend.web.blocked import block_reason
from backend.web.newest import recent_years, with_newest_lines
from backend.web.news_query import news_topic
from backend.web.rank import select_evidence
from backend.web.reader import read_url
from backend.web.search import search
from backend.web.search_rank import rank_hits, results_look_off_topic
from backend.web.winners import only_the_winner, winner_lines, with_year

SHOW_BROWSER = os.environ.get("SEARCH_SHOW_BROWSER", "1") != "0"
NOISE = re.compile(r"/(no_)?think\b|[\"“”]|https?://\S+", re.IGNORECASE)
EXTRA_TRIES = 2  # more links than needed, because some pages fail


def clean_query(text, fallback):
    query = " ".join(NOISE.sub(" ", text or "").split())
    return query if len(query.split()) > 1 or len(fallback.split()) <= 2 else fallback


def find_hits(query, request):
    hits, note = search(query)
    if (not hits or results_look_off_topic(hits, query)) and request.lower() != query.lower():
        better, _ = search(request)
        if better and not results_look_off_topic(better, request):
            return better, "", request
    return hits, note, query


def read_best(hits, want):
    """[(hit, page)] for the pages that could be read, and the sites that blocked us."""
    tried = hits[:want + EXTRA_TRIES]
    first = read_url(tried[0].url, use_browser=SHOW_BROWSER)  # shown in the live view
    with ThreadPoolExecutor(4) as pool:
        others = list(pool.map(lambda hit: read_url(hit.url, use_browser=False), tried[1:]))
    pairs = list(zip(tried, [first] + others))
    good = [(hit, page) for hit, page in pairs if page.ok]
    blocked = [hit.host for hit, page in pairs if block_reason(page.error)]
    if not good:  # pages that only work with JavaScript: the browser can run it
        good = [(hit, page) for hit in tried[1:3] for page in [read_url(hit.url)] if page.ok]
    return good[:want], blocked


def passages_for(turn, pages, question):
    """pages: [(source number, label, text)] -> the passages that answer, grouped by source."""
    chosen = select_evidence([(label, text) for _n, label, text in pages], question,
                             turn.limits.evidence_chars, recent_years=recent_years(turn.today))
    blocks, last = [], 0
    for passage in chosen:
        number, label, _text = pages[passage.source - 1]
        if number != last:
            blocks.append(f"[{number}] {label}")
            last = number
        blocks.append(passage.text)
    return "\n".join(blocks)


def web_search(args, turn):
    this_year = int(recent_years(turn.today)[0])
    query = with_year(clean_query(args["input"], turn.request), turn.message, this_year)
    topic = news_topic(query, turn.message)
    news = news_result(topic, turn) if topic else None
    if news:
        return news
    hits, note, query = find_hits(query, turn.request)
    if not hits:
        return Result(note or "No results", ok=False,
                      reply=f"I could not search the web just now. {note}".strip())
    hits = rank_hits(hits, query)
    good, blocked = read_best(hits, turn.limits.pages)
    found = [(page.title or hit.title, page.url, hit.snippet + "\n" + page.text, hit.host) for hit, page in good]
    if not found:  # the search summaries are better than nothing
        found = [(h.title, h.url, h.snippet, h.host) for h in hits[:5] if h.snippet]
    pages = [(turn.add_source(title, url), f"{title} ({host})", text) for title, url, text, host in found]
    evidence = passages_for(turn, pages, f"{query} {turn.request}")
    whole = "\n".join(f"[{n}] {label}\n{text}" for n, label, text in pages)
    evidence = with_newest_lines(whole, evidence, turn.request, turn.today)[0]
    age = age_line(f"{turn.request} {query}", whole)
    winners = winner_lines(turn.message, whole, this_year)  # last, so it is read right before the question
    if only_the_winner(turn.message, winners):
        evidence = ""
    evidence = "\n\n".join(part for part in (age, evidence, winners) if part)
    trace = f"Searched “{query}”. Read: " + (", ".join(host for _t, _u, _x, host in found) or "nothing")
    if blocked:
        trace += ". Skipped (blocked): " + ", ".join(dict.fromkeys(blocked))
    listed = [(title, url) for title, url, _x, _h in found]
    answer, number = age_answer(turn.message, turn.request, whole)
    if answer:
        title, url = turn.sources[number - 1]
        return Result(trace, reply=f"{answer}\n\nSource: [{title[:80]}]({url})", listed=listed)
    return Result(trace, evidence=evidence, ok=bool(evidence), listed=listed)
