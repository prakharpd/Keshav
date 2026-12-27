"""
Open one website or link the person means, show it in the live view and
read it. "Open the second one" works on the last list that was shown.
"""

import re

from backend.tools.base import Result
from backend.tools.page_reading import evidence_from, links_now, stopped_by_check
from backend.tools.places import PLACE, pointed_at
from backend.tools.refused import refusal
from backend.tools.words import LINK, words
from backend.web.blocked import BOT_CHECK_ERROR, forget_block
from backend.web.reader import read_url
from backend.web.search import search
from backend.web.text import host_of

THAT_ONE = re.compile(r"\b(open|visit|read)\b.*\b(it|that|this)\b", re.IGNORECASE)
WANTS_LIST = words("headlines?|top|list|stories|links|articles|posts|titles")
ONLY_OPEN = re.compile(r"^\W*(please )?(can you )?(go to|open|visit|load)\s+\S+( website| site)?\W*$", re.IGNORECASE)
NOT_HEADLINE = re.compile(r"^\d+\s+\w+|^(sign|log) ?in|privacy|terms|cookie|subscribe", re.IGNORECASE)
SHOWN = 10
HOW_MANY = re.compile(r"\btop\s+(\d+)\b|\b(\d+)\s+(headlines|stories|links|articles|posts|titles)\b", re.IGNORECASE)


def chosen_link(message, session):
    """The link from the last list that the person points at, or ""."""
    listed = session.listed()
    if listed and PLACE.search(message):
        return (pointed_at(message, listed) or ["", ""])[1]
    last = session.turns[-1] if session.turns else {}
    # "open it" right after a web answer means its first source, after a file it means the file
    if THAT_ONE.search(message) and last.get("listed") and not last.get("files"):
        return last["listed"][0][1]
    return ""


def address(args, turn):
    """(address, True when the person gave it or pointed at it)."""
    typed = LINK.search(turn.message)
    if typed:
        url, sure = typed.group(0), True
    else:
        url, sure = chosen_link(turn.message, turn.session), True
    if not url:
        guess = LINK.search(args["input"] or "")
        url, sure = (guess.group(0) if guess else ""), False
    url = url.rstrip(".,!?)")
    if url and not url.startswith("http"):
        url = "https://" + url
    return url, sure


def headlines(links):
    """Links that read like titles, not menu entries."""
    return [(text, url) for text, url in links
            if len(text) >= 18 and len(text.split()) >= 3 and not NOT_HEADLINE.search(text)]


def open_page(args, turn):
    url, sure = address(args, turn)
    page = None
    if url:
        forget_block(host_of(url))  # asked for by name: try again
        page = read_url(url)
    if not sure and (page is None or not page.ok):  # the model guessed wrong: search for it
        hits, _ = search(args["input"] or turn.request)
        if hits:
            url = hits[0].url
            page = read_url(url)
    if page is None:
        return Result("No address", ok=False, reply="Which website or link should I open?")
    if not page.ok and page.error == BOT_CHECK_ERROR:
        return stopped_by_check(url)
    if not page.ok:
        return refusal(url, page.error) or Result(page.error, ok=False, reply=f"I could not open {url}: {page.error}")
    return opened(turn, page)


def opened(turn, page):
    title = page.title or host_of(page.url)
    links = headlines(links_now())[:30]
    text = f"Opened {title} ({page.url})"
    if WANTS_LIST.search(turn.message) and links:
        asked = HOW_MANY.search(turn.message)
        top = links[:int(asked.group(1) or asked.group(2)) if asked else SHOWN]
        rows = "\n".join(f"{i}. [{name[:110]}]({link})" for i, (name, link) in enumerate(top, 1))
        return Result(text, reply=f"Top items on [{title}]({page.url}):\n\n{rows}", listed=top)
    if ONLY_OPEN.match(turn.message):
        return Result(text, listed=links, reply=f"I opened [{title}]({page.url}). You can see it in the browser panel.")
    return Result(text, evidence=evidence_from(turn, title, page.url, page.text), listed=links)
