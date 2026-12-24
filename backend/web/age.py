"""Small models are bad at working out ages. When a page gives a birth date, code does the sum."""

import re
from datetime import date

from backend.web.date_find import find_dates

ASKS_AGE = re.compile(r"\b(how old|age)\b", re.IGNORECASE)
BORN = re.compile(r"\bborn\b[^.\n]{0,60}", re.IGNORECASE)
BEFORE = 200  # the person's name has to stand this close before "born"
NOT_NAMES = {"how", "what", "who", "when", "where", "which", "is", "are", "was", "the", "his", "her", "their",
             "age", "old"}


ONLY_AGE = re.compile(r"^\W*(and\s+)?(how old\b|what('s| is) the age\b)", re.IGNORECASE)


def names_in(request):
    """The capital words that are not question words, in order: most likely who is meant."""
    found = [word for word in re.findall(r"\b[A-Z][a-z]+", request) if word.lower() not in NOT_NAMES]
    return list(dict.fromkeys(found))


def birth(names, text, every=False):
    """(the birth date written after one of the names, or after all of them; its place)."""
    wanted = all if every else any
    for match in BORN.finditer(text):
        around = text[max(match.start() - BEFORE, 0):match.start()].lower()
        born = next((found for found in find_dates(match.group(0)) if found.day), None)
        if born and wanted(name.lower() in around for name in names):
            return born, match.start()
    return None, 0


def age_on(born, today):
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def age_line(request, text):
    """"Born 7 March 1961, so the age today is 65." or "" when unsure."""
    names = names_in(request)
    born = birth(names, text)[0] if names and ASKS_AGE.search(request) else None
    return f"Worked out by code: born {born.text}, so the age today is {age_on(born, date.today())}." if born else ""


def age_answer(message, request, text):
    """(a whole answer, the number of its source) when only an age was asked and both
    the first and last name stand next to the birth date. ("", 0) otherwise."""
    names = names_in(request)
    if len(names) < 2 or not ONLY_AGE.search(message):
        return "", 0
    born, place = birth(names, text, every=True)
    marks = re.findall(r"^\[(\d+)\] ", text[:place], re.MULTILINE)
    if not (born and marks):
        return "", 0
    answer = f"{' '.join(names)} was born on {born.text}, so the age today is **{age_on(born, date.today())}**."
    return answer, int(marks[-1])
