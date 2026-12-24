"""Clicking and typing on the page that is open in the live view."""

import re

from backend.browser import browser_run, page_address
from backend.browser.elements import click, controls, fill
from backend.browser.user_input import go_back as step_back
from backend.tools.base import Result
from backend.tools.page_reading import focus, read_page
from backend.tools.words import words
from backend.web.text import tokens

RISKY = words("buy|pay|order|checkout|submit|send|delete|confirm|subscribe|purchase|book|sign up|register|post")
BOXES = ("textbox", "searchbox", "combobox")
BUTTONS = ("link", "button", "checkbox", "radio", "tab", "menuitem")
ENTER = words("search|enter|submit|go")
WANTS_FACTS = words(r"tell|what|who|when|where|how|why|which|summar\w*|explain|read")
TYPE_FIELDS = {"box": {"type": "string"}, "text": {"type": "string"}}
MOST_CHOICES = 12


def same_words(control, wanted):
    return len(wanted & set(tokens(control["name"], keep_stopwords=True)))


def pick_control(turn, wanted, roles):
    """The control on the page that fits the words best; the model decides a tie."""
    found = [c for c in browser_run(lambda session: controls(session.page)) if c["role"] in roles]
    exact = [c for c in found if c["name"].strip().lower() == wanted.strip().lower()]
    if exact or len(found) < 2:
        return (exact or found or [None])[0]
    asked = set(tokens(wanted, keep_stopwords=True))
    scored = sorted(found, key=lambda c: -same_words(c, asked))
    if same_words(scored[0], asked) > same_words(scored[1], asked):
        return scored[0]
    choices = {f"{c['role']} {c['name'][:50] or '(no name)'} #{i}": c for i, c in enumerate(scored[:MOST_CHOICES])}
    schema = {"type": "object", "properties": {"element": {"type": "string", "enum": list(choices)}},
              "required": ["element"], "additionalProperties": False}
    ask = f"The person asked: {turn.message}\nWhich element on the page is meant by: {wanted}"
    return choices.get(turn.llm.choose([{"role": "user", "content": ask}], schema).get("element"))


def check_click(args, turn):
    args["control"] = pick_control(turn, args["input"], BUTTONS)  # chosen once, used by click_on
    name = (args["control"] or {}).get("name", "")
    return f"This clicks “{name}” on {page_address()}." if RISKY.search(name) else ""


def click_on(args, turn):
    target = args.get("control")
    if not target:
        return Result("Nothing to click", ok=False, reply=f"I found nothing to click for “{args['input']}”.")
    browser_run(lambda session: click(session.page, target["ref"]))
    return after(turn, f"Clicked “{target['name']}”")


def type_into(args, turn):
    target = pick_control(turn, args.get("box") or "search", BOXES)
    if not target:
        return Result("No text box", ok=False, reply="I found no box to type into on this page.")
    text = args.get("text", "")
    press = bool(ENTER.search(turn.message)) or re.search("search", target["name"], re.I) is not None
    browser_run(lambda session: fill(session.page, target["ref"], text, press))
    return after(turn, f"Typed “{text}” into “{target['name'] or 'the box'}”")


def go_back(args, turn):
    browser_run(step_back)
    return after(turn, "Went back")


def after(turn, what):
    """Says where we are now. Reads the page too, when the person wants to know
    something, or for a large model that plans its next step from it."""
    title, url = browser_run(lambda session: (session.page.title(), session.page.url))
    if turn.limits.tier == "large" or WANTS_FACTS.search(turn.message):
        focus(turn, title)
        result = read_page({}, turn)
        result.text = f"{what}. {result.text}"
        return result
    return Result(f"{what}. Now on {title}", reply=f"{what}. The page is now [{title}]({url}).")
