"""
Steps on a web page that need no thinking: "click X", "search wikipedia for X",
"go back" and "what does this page say about X".
"""

import re

from backend.tools.open_page import chosen_link
from backend.tools.places import PLACE
from backend.tools.words import LINK, changes

CLICK = re.compile(r"^\W*(?:(?:please|now|ok|okay|then|can you|could you)\s+)*(?:click|tap|press)\s+(?:on\s+)?"
                   r"(?:the\s+)?(?:(?:link|button|tab)\s+)?(.+)$", re.IGNORECASE)
AND_THEN = re.compile(r"[,.]?\s+(?:and|then)\s+.*$", re.IGNORECASE)
KIND = re.compile(r"\s+(?:link|button|tab)\W*$", re.IGNORECASE)


def click_words(message):
    """What to click: "click on the Sign in button and tell me ..." -> "Sign in"."""
    found = CLICK.match(message)
    return KIND.sub("", AND_THEN.sub("", found.group(1))).strip(" .?!\"'“”") if found else ""


def page_choice(turn, named):
    """(tool, its input), or None. `named`: the tools that may be used now."""
    if "search_site" in named:
        return named["search_site"], {"input": ""}  # the tool finds the words itself
    if "go_back" in named:
        return named["go_back"], {"input": ""}
    target = click_words(turn.message)
    if target and PLACE.search(target) and chosen_link(target, turn.session) and "open_page" in named:
        return named["open_page"], {"input": chosen_link(target, turn.session)}
    if target and "click_on" in named:
        return named["click_on"], {"input": target}
    if "read_page" in named and not changes(turn.message) and not LINK.search(turn.message):
        return named["read_page"], {"input": ""}
    return None
