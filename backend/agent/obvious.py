"""Choices code can make on its own, so the model is not even asked."""

import re

from backend.agent.fill import line_to_remove
from backend.agent.on_page import page_choice
from backend.tools.open_page import chosen_link
from backend.tools.paths import typed_name
from backend.tools.places import PLACE, pointed_at
from backend.tools.words import FILE_NAME, LINK, changes, words

GO_THERE = words("open|visit|read|go")
SEARCH = words("search|google|look up|find out")
MORE_ABOUT = re.compile(r"\b(more|details?|explain|tell me about)\b", re.IGNORECASE)
SHOW_FILE = re.compile(r"\b(what'?s|what is|show|read|open|cat)\b[^.?!]*(\b(that|the|this|my) file\b|" +
                       FILE_NAME.pattern + ")", re.IGNORECASE)
LIST_ITEM = re.compile(r"^\s*(?:[-*•]|\d+\.)\s+(.+)$", re.MULTILINE)
MOST_WORDS = 14


def item_meant(message, session):
    """"tell me more about the second one": the words of that bullet in the last answer."""
    if not (PLACE.search(message) and MORE_ABOUT.search(message) and session.turns):
        return ""
    last = session.turns[-1]
    items = LIST_ITEM.findall(last["reply"].split("\n**Sources**")[0]) or [title for title, _url in last["listed"]]
    plain = re.sub(r"\]\([^)]*\)|\[\d+\]|[\[\]*_`#]|[✔⚠].*", "", pointed_at(message, items) or "")
    return " ".join(plain.split()[:MOST_WORDS])


# "what is 15% of 240", "12*(3+4)?": nothing but a sum
PURE_SUM = re.compile(r"^\s*(?:what\s+is|what's|calculate|how much is)?\s*"
                      r"(\(*\d[\d,.\s()]*(?:(?:%\s*of|[-+*/x×÷^])[\d,.\s()]*\d\)*)+)\s*[=?.]*\s*$", re.IGNORECASE)


def obvious_choice(turn, tools):
    """A typed address, "open the second one" or "what is in that file" needs no thinking."""
    if turn.steps:
        return None
    named = {tool.name: tool for tool in tools}
    if "edit_file" in named and line_to_remove(turn):
        return named["edit_file"], {}
    on_page = page_choice(turn, named)
    if on_page or changes(turn.message) or SEARCH.search(turn.message):
        return on_page
    total = PURE_SUM.match(turn.message)
    if total and "calculate" in named:
        return named["calculate"], {"input": total.group(1).strip()}
    typed = LINK.search(turn.message)
    last = turn.session.turns[-1] if turn.session.turns else {}
    wants_that = GO_THERE.search(turn.message) or (MORE_ABOUT.search(turn.message) and last.get("shown"))
    picked = chosen_link(turn.message, turn.session) if wants_that else ""
    link = typed.group(0) if typed else picked
    if link and "open_page" in named:
        return named["open_page"], {"input": link}
    item = item_meant(turn.message, turn.session)
    if item and "web_search" in named:
        turn.request = f"Tell me more about: {item}"
        return named["web_search"], {"input": item}
    if SHOW_FILE.search(turn.message) and "read_file" in named:
        return named["read_file"], {"input": typed_name(turn.message)}
    return None
