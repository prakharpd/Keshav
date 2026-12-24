"""
What a bigger model gets to see between two steps: the last result, and what
it could click or fill in on the open page. Small models lose the thread with
this much text, so code guides them instead.
"""

from backend.browser import browser_run, page_address
from backend.browser.elements import controls
from backend.web.text import clip

SHARE = 4  # the last result may take a quarter of the room for page text
MOST_CONTROLS = 40


def last_result(turn):
    result = turn.steps[-1][2]
    shown = clip(result.evidence or result.reply or result.text, turn.limits.evidence_chars // SHARE)
    return f"\n\nThe last step showed:\n{shown}"


def open_page_controls():
    address = page_address()
    if not address:
        return ""
    try:
        found = browser_run(lambda session: controls(session.page))
    except Exception:
        return ""
    names = list(dict.fromkeys(f"{c['role']} “{c['name'][:60]}”" for c in found if c["name"].strip()))
    return f"\n\nThe open page is {address}. On it are: " + ", ".join(names[:MOST_CONTROLS]) if names else ""


def after_a_step(turn):
    if turn.limits.tier == "small":
        return ""
    return last_result(turn) + (open_page_controls() if turn.limits.tier == "large" else "")
