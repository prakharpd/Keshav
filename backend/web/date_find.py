"""
Find the dates in a text: "June 28, 2026", "21 Dec 2026", "2026-12-21",
"October 2026" and a bare year. Each one is returned with its place in the text.
"""

import re
from collections import namedtuple

MONTHS = "january february march april may june july august september october november december".split()
SHORT = {"sept": 9}
MONTH = r"(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec)"
DAY = r"(\d{1,2})(?:st|nd|rd|th)?"
FLAGS = re.IGNORECASE

# From the most exact to the least exact. A found date is blanked, so the next pattern cannot match it again.
PATTERNS = [
    ("month_day_year", re.compile(rf"\b{MONTH}\.?\s+{DAY},?\s+(\d{{4}})\b", FLAGS)),
    ("day_month_year", re.compile(rf"\b{DAY}\s+(?:of\s+)?{MONTH}\.?,?\s+(\d{{4}})\b", FLAGS)),
    ("iso", re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")),
    ("month_year", re.compile(rf"\b{MONTH}\.?,?\s+(\d{{4}})\b", FLAGS)),
    ("year", re.compile(r"\b((?:19|20)\d\d)\b")),
]

Found = namedtuple("Found", "text year month day start")


def month_number(word):
    word = word.lower().rstrip(".")
    return SHORT.get(word) or next(i for i, name in enumerate(MONTHS, start=1) if name.startswith(word[:3]))


def make_date(kind, parts, text, start):
    if kind == "month_day_year":
        return Found(text, int(parts[2]), month_number(parts[0]), int(parts[1]), start)
    if kind == "day_month_year":
        return Found(text, int(parts[2]), month_number(parts[1]), int(parts[0]), start)
    if kind == "iso":
        return Found(text, int(parts[0]), int(parts[1]), int(parts[2]), start)
    if kind == "month_year":
        return Found(text, int(parts[1]), month_number(parts[0]), None, start)
    return Found(text, int(parts[0]), None, None, start)


def find_dates(text):
    """Every date in the text, from exact ones ("June 28, 2026") to a bare year ("2026")."""
    found, left = [], text or ""
    for kind, pattern in PATTERNS:
        for match in pattern.finditer(left):
            found.append(make_date(kind, match.groups(), match.group(0), match.start()))
        left = pattern.sub(lambda m: " " * len(m.group(0)), left)
    return found
