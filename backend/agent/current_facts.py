"""
Questions about "the current ..." (who is the prime minister, the latest model).

A page lists old and new holders side by side. For these questions the
passages that mention this year or last year are more likely to be the answer.
For "the latest ..." questions code also does the date sorting itself: a small
model that reads a long list often picks an old row instead of the newest one.
"""

import re

from backend.agent.date_find import find_dates
from backend.web.text import tokens

ASKS_FOR_CURRENT = re.compile(r"\b(who (?:is|are) the|current|currently|latest|newest|now|today|incumbent|as of)\b", re.IGNORECASE)


def asks_for_current(question):
    return bool(ASKS_FOR_CURRENT.search(question or ""))


def recent_years(today):
    """This year and last year, from a date text like 'Tuesday, 22 December 2026'."""
    found = re.search(r"\b(20\d\d)\b", today or "")
    return (found.group(1), str(int(found.group(1)) - 1)) if found else ()


LATEST = re.compile(r"\b(latest|newest|most recent|just released|newly released|last released)\b", re.IGNORECASE)
RECENCY_WORDS = {"latest", "newest", "recent", "recently", "current", "currently", "newly"}
GENERIC_WORDS = {"model", "models", "release", "released", "releases", "launch", "launched", "version", "versions", "new", "llm", "llms", "ai", "update", "updates"}
HEAD = re.compile(r"\[(\d{1,2})\] ")
ABOUT_THE_PAGE = re.compile(r"(retrieved|accessed|archived|updated|modified|published|posted|copyright)\W{0,3}(on\W{0,3})?$", re.IGNORECASE)


def asks_for_latest(question):
    return bool(LATEST.search(question or ""))


def words_of_the_date(line, dates, index):
    """The words a date belongs to: the text before it, back to the date before
    ("Claude Opus 5.6 December 21, 2026"), or, when the line starts with the date, the text after it."""
    date = dates[index]
    floor = dates[index - 1].start + len(dates[index - 1].text) if index else 0
    before = line[max(floor, date.start - 120):date.start + len(date.text)]
    end = dates[index + 1].start if index + 1 < len(dates) else len(line)
    after = line[date.start:min(end, date.start + 120)] if date.start < 4 else ""
    return before, after


def newest_dated_lines(evidence, question, today, limit=4):
    """A list of (day, line, date text): the places in the pages that are about the question's
    subject ("claude", "google gemini") and hold the newest dates, newest first, each with its
    source number. Dates after today are left out, and so is a date that is only about the
    page ("Updated Dec 23")."""
    words = set(tokens(question)) - RECENCY_WORDS
    subject = words - GENERIC_WORDS or words
    now = max(((d.year, d.month, d.day) for d in find_dates(today) if d.day), default=(9999, 12, 31))
    source, found, seen = "", [], set()
    for line in evidence.splitlines():
        head = HEAD.match(line)
        if head:
            source = head.group(1)
            continue
        dates = sorted((d for d in find_dates(line) if d.day), key=lambda d: d.start)
        for index, date in enumerate(dates):
            day = (date.year, date.month, date.day)
            piece = next((p for p in words_of_the_date(line, dates, index) if len(subject & set(tokens(p))) * 2 >= len(subject)), "")
            about_page = ABOUT_THE_PAGE.search(line[max(0, date.start - 25):date.start])  # "Retrieved 2026-12-17"
            if piece and not about_page and day <= now and (source, piece) not in seen:
                seen.add((source, piece))
                found.append((day, f"- [{source}] {piece.strip()}", date.text))
    found.sort(key=lambda item: item[0], reverse=True)
    return found[:limit]


def with_newest_lines(pages, evidence, question, today):
    """For "latest" questions: the evidence with the newest dated lines in front, and one
    short sentence that tells the model which date is the newest. Code looks through the
    whole pages (`pages`), because the few passages the model gets may miss the newest row."""
    found = newest_dated_lines(pages, question, today) if asks_for_latest(question) else []
    if not found:
        return evidence, "", None
    lines = "\n".join(text for _day, text, _when in found)
    head = "Newest dated lines of the sources (sorted by code, newest first):\n" + lines + "\n\n"
    note = f"\n(The newest date found for this subject is {found[0][2]}. Answer with the item or items dated that day.)"
    only_newest = "\n".join(text for day, text, _when in found if day == found[0][0])
    return head + evidence, note, (found[0][0], only_newest)


def picked_older(answer, newest_day):
    """True when the answer names dates and none of them is the newest day.
    A small model often picks the famous older item (the "flagship") instead of the newest."""
    days = {(d.year, d.month, d.day) for d in find_dates(answer) if d.day}
    return bool(days) and newest_day not in days
