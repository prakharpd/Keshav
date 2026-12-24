"""Reading the page that is open in the live view, just as it is now."""

import re

from backend.browser import browser_run
from backend.browser.links import page_links
from backend.tools.base import Result
from backend.web.blocked import bot_check_in
from backend.web.html_text import extract_text
from backend.web.rank import select_evidence
from backend.web.text import host_of


# "click on X and tell me where it is": only the last part is the question
ASKED = re.compile(r"\b(?:and|then)\s+(?:then\s+)?((?:tell|summar|explain|find out|what|who|when|where|which|how)\w*\b.*)$",
                   re.IGNORECASE)


def look():
    """(title, address, text) of the open page."""
    title, url, html = browser_run(lambda session: (session.page.title(), session.page.url, session.page.content()))
    return title or host_of(url), url, extract_text(html, url)


def links_now():
    """(text, address) of every link on the open page. Empty when they cannot be read."""
    try:
        return browser_run(lambda session: page_links(session.page))
    except Exception:
        return []


def focus(turn, title):
    """After orders like "go to X, click Y and ...", the question is about the page we ended on."""
    found = ASKED.search(turn.message)
    if not found:
        return
    turn.question = f"About {title}: {found.group(1)}"
    if turn.limits.tier == "small":
        for _name, _args, result in turn.steps:
            result.evidence = ""  # the pages on the way would only confuse it


def evidence_from(turn, title, url, text):
    """The parts of a page that fit the question, with a source number."""
    number = turn.add_source(title, url)
    chosen = select_evidence([(title, text)], turn.question or turn.request, turn.limits.evidence_chars,
                             per_source_share=1.0)
    return f"[{number}] {title}\n" + "\n".join(passage.text for passage in chosen)


def stopped_by_check(url):
    return Result(f"{host_of(url)} shows a bot check", ok=False, blocked_url=url)


def read_page(args, turn):
    title, url, text = look()
    if bot_check_in(title, text):
        return stopped_by_check(url)
    if not text:
        return Result("The page has no text", ok=False, reply=f"[{title}]({url}) has no text I can read.")
    return Result(f"Read the open page, {title}", evidence=evidence_from(turn, title, url, text))
