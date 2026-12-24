"""
Check the dates in an answer against the pages.

A small model that cannot find a date in the pages still writes one
("released on June 28, 2026"). Or it takes a real date that belongs to
another row of a list. Code can catch both without understanding anything:
the date must stand in the pages NEXT TO the names the sentence is about.
A date the user or today's date gives is always fine.
"""

import math
import re

from backend.agent.name_check import COMMON_CAPITALS, SENTENCES
from backend.web.date_find import find_dates
from backend.web.text import STOPWORDS

NEAR = 300  # most characters before a date in a page that may hold the names it belongs to
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9.\-]*")


def key_terms(sentence, dates):
    """The names and version numbers of a sentence ("claude", "opus", "5.6"), without its dates.
    The first word is skipped: a capital letter there says nothing."""
    for date in dates:
        sentence = sentence.replace(date.text, " ")
    terms = set()
    for number, word in enumerate(WORD.findall(sentence)):
        word = word.strip(".-")
        if word.isdigit() or len(word) < 2:
            continue
        has_digit = any(c.isdigit() for c in word)
        is_name = word[0].isupper() and number > 0 and word.lower() not in STOPWORDS | COMMON_CAPITALS
        if has_digit or is_name:
            terms.add(word.lower())
    return terms


def day_of(date):
    return (date.year, date.month, date.day)


def context_of(place, earlier, evidence):
    """The words that go with a date in a page: the text before it, back to the
    last DIFFERENT date (a list row ends with its date), and the rest of the
    line when the date starts the line ("December 21, 2026: Anthropic released ...")."""
    start = max(0, place.start - NEAR)
    for other in reversed(earlier):
        if day_of(other) != day_of(place):
            start = max(start, other.start + len(other.text))
            break
    text = evidence[start:place.start]
    line_start = evidence.rfind("\n", 0, place.start) + 1
    if not evidence[line_start:place.start].strip(" -*|:"):
        end = evidence.find("\n", place.start)
        text += evidence[place.start:end if end > 0 else len(evidence)]
    return text.lower()


def stands_near(date, terms, evidence):
    """True when the date is in the evidence with at least half of the terms around it
    (with no terms, the date only has to be in the evidence)."""
    needed = math.ceil(len(terms) / 2)
    places = sorted((d for d in find_dates(evidence) if d.month), key=lambda d: d.start)
    for index, place in enumerate(places):
        same = day_of(place) == day_of(date) or (date.day is None and place[1:3] == date[1:3])
        if same and sum(1 for t in terms if t in context_of(place, places[:index], evidence)) >= needed:
            return True
    return False


def unsupported_dates(answer, evidence, *free):
    """Dates in the answer that the pages do not give next to the names of their sentence.
    `free`: texts whose dates are always fine (the question, today's date)."""
    free_dates = {(d.year, d.month, d.day) for text in free for d in find_dates(text)}
    bad = []
    for sentence in SENTENCES.split(answer or ""):
        dates = find_dates(sentence)
        terms = key_terms(sentence, dates)
        for date in dates:
            if (date.year, date.month, date.day) in free_dates:
                continue
            if date.month is None:  # a bare year: fine when any page has it
                supported = any(d.year == date.year for d in find_dates(evidence))
            else:
                supported = stands_near(date, terms, evidence)
            if not supported:
                bad.append(date)
    return bad


def drop_dates(answer, dates):
    """"released on June 28, 2026" -> "released", for answers where the date is a side note."""
    for date in dates:
        said = rf"\s*\(?\b(?:on|in|by|since|from|dated|as of)\s+(?:the\s+)?{re.escape(date.text)}\)?"
        answer = re.sub(said, "", answer, flags=re.IGNORECASE)
    return answer


def hide_dates(answer, dates):
    """Replace dates that no page gives, so a made-up date is never shown as a fact."""
    for date in dates:
        answer = answer.replace(date.text, "(date not found in the pages)")
    return answer
