"""Searching on one website with its own search box, the way a person does."""

import re

from backend.browser import browser_open, browser_run
from backend.browser.elements import controls, fill
from backend.tools.base import Result
from backend.tools.page_reading import evidence_from, focus, links_now, look, stopped_by_check
from backend.tools.words import LINK, words
from backend.web.blocked import bot_check_in
from backend.web.search import search
from backend.web.text import host_of, tokens

SITES = {"wikipedia": "https://en.wikipedia.org", "youtube": "https://www.youtube.com",
         "github": "https://github.com", "reddit": "https://www.reddit.com", "imdb": "https://www.imdb.com",
         "stack overflow": "https://stackoverflow.com", "arxiv": "https://arxiv.org"}
NAMES = "|".join(SITES)
# not "news on github copilot": the name has to end the thought
NAMED = re.compile(rf"\b(?:on|to|from|at|open|visit|search)\s+({NAMES})(?=\W*(?:$|and\b|then\b|for\b|search\b))", re.IGNORECASE)
WHERE = re.compile(rf"(?:\b(?:on|to|from|at|in)\s+)?(?:{LINK.pattern}|\b(?:{NAMES})\b)", re.IGNORECASE)
LOOK_FOR = re.compile(r"\bsearch\s+(?:for\s+|up\s+)?(.+)", re.IGNORECASE)
NEXT_JOB = re.compile(r"[,.]?\s+(?:and|then)\s+(?:then\s+)?(?:tell|show|open|click|read|summar|give|find|save|write|"
                      r"what|who|when|how|list)\w*\b.*", re.IGNORECASE)
WANTS_FACTS = words(r"tell|what|who|when|where|how|why|which|summar\w*|explain|find out")
BOXES = ("searchbox", "combobox", "textbox")
LOOKS = 3
BETWEEN_LOOKS_MS = 1000
SHOWN = 6
LONG_PAGE = 1500  # characters. An article, not a list of results


def site_in(message):
    """The address of the site the person named, or ""."""
    typed = LINK.search(message)
    if typed:
        return typed.group(0) if typed.group(0).startswith("http") else "https://" + typed.group(0)
    named = NAMED.search(message)
    return SITES[named.group(1).lower()] if named else ""


def words_in(message):
    """What to look for: "search wikipedia for alan turing and tell me ..." -> "alan turing"."""
    found = LOOK_FOR.search(" ".join(WHERE.sub(" ", message).split()))
    return NEXT_JOB.sub("", found.group(1)).strip(" .?!\"'") if found else ""


def can_search_site(turn):
    return bool(site_in(turn.message) and words_in(turn.message))


def search_box():
    """The search box of the open page. Some sites draw it a moment after the page has loaded."""
    for _look in range(LOOKS):
        found = [c for c in browser_run(lambda session: controls(session.page)) if c["role"] in BOXES]
        named = [c for c in found if c["role"] == "searchbox" or "search" in c["name"].lower()]
        if named:
            return named[0]
        browser_run(lambda session: session.wait(BETWEEN_LOOKS_MS))
    return None


def result_links(links, wanted):
    """Links whose words are about what was looked for, best ones first."""
    asked = set(tokens(wanted))
    scored = [(len(asked & set(tokens(text))), text, url) for text, url in links if len(text) > 8]
    good = sorted((row for row in scored if row[0] * 2 >= len(asked)), key=lambda row: -row[0])
    return [(text[:110], url) for _score, text, url in good[:SHOWN]]


def as_list(site, wanted, links):
    if not links:
        return Result("Nothing found", ok=False, reply=f"I found nothing for “{wanted}” on {host_of(site)}.")
    rows = "\n".join(f"{i}. [{text}]({url})" for i, (text, url) in enumerate(links, 1))
    return Result(f"Searched {host_of(site)} for “{wanted}”", listed=links,
                  reply=f"Results for “{wanted}” on {host_of(site)}:\n\n{rows}")


def without_box(site, wanted):
    """No box to type in: a web search for this site only."""
    hits, _note = search(f"{wanted} site:{host_of(site)}")
    return as_list(site, wanted, [(hit.title, hit.url) for hit in hits if hit.host in host_of(site)][:SHOWN])


def search_site(args, turn):
    site, wanted = site_in(turn.message), words_in(turn.message) or args["input"]
    if browser_open(site).startswith("Blocked"):
        return stopped_by_check(site)
    box = search_box()
    if not box:
        return without_box(site, wanted)
    browser_run(lambda session: fill(session.page, box["ref"], wanted, True))
    title, url, text = look()
    if bot_check_in(title, text):
        return stopped_by_check(url)
    links = result_links(links_now(), wanted)
    focus(turn, title)
    if not WANTS_FACTS.search(turn.message):
        turn.question = f"What does the page say about {wanted}, in short?"
    article = set(tokens(wanted)) <= set(tokens(title)) and len(text) > LONG_PAGE
    if article or WANTS_FACTS.search(turn.message) or not links:
        return Result(f"Searched {host_of(site)} for “{wanted}”. Now on {title}", listed=links,
                      evidence=evidence_from(turn, title, url, text))
    return as_list(site, wanted, links)
