"""When is a tool worth offering? Plain checks on the message and the session."""

import re

from backend.browser import page_address
from backend.tools.words import ADD, CREATE, FILE, LINK, POINTS_BACK, changes, words

OPEN_WORDS = words("open|click|visit|go to|website|site|page|link|url|headlines")
PAGE_WORDS = words("click|press|tap|button|search box|text box|fill (in|out)|(type|enter) .+ (in|into)|search for")
THIS_PAGE = words("(this|the|that|current|open) (web ?)?(page|site|website|article)")
GO_BACK = re.compile(r"^\W*(please\s+)?go back\W*(and\b.*)?$|\b(previous|last) page\b|\bpage before\b", re.IGNORECASE)
SUM = re.compile(r"\d\s*([-+*/^%x×÷]|\b(plus|minus|times|divided|multiplied|percent)\b)\s*[\d(]|\d\s*%\s*of\s*\d|"
                 r"\b(square root|sqrt|calculate)\b.*\d", re.IGNORECASE)


def has(choices):
    pattern = words(choices)
    return lambda turn: bool(pattern.search(turn.message))


def has_sum(turn):
    return bool(SUM.search(turn.message))


def about_files(turn):
    return bool(FILE.search(turn.message) or (turn.session.files() and POINTS_BACK.search(turn.message)))


def can_write(turn):
    """A new file: a change word, something about files, and not just adding to an old one."""
    return changes(turn.message) and about_files(turn) and bool(CREATE.search(turn.message) or not turn.session.files())


def can_edit(turn):
    return changes(turn.message) and about_files(turn) and bool(ADD.search(turn.message)
                                                                or not CREATE.search(turn.message))


def can_open(turn):
    return bool(LINK.search(turn.message) or OPEN_WORDS.search(turn.message)
                or (turn.session.listed() and POINTS_BACK.search(turn.message)))


def can_use_page(turn):
    return bool(PAGE_WORDS.search(turn.message) and page_address())


def about_page(turn):
    return bool(THIS_PAGE.search(turn.message) and page_address())


def can_go_back(turn):
    return bool(GO_BACK.search(turn.message) and page_address())
