"""Which one do they mean: "the second one", "item 3", "#2", "the last link"."""

import re

PLACES = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3, "fifth": 4,
          "5th": 4, "last": -1}
PLACE = re.compile(r"\b(" + "|".join(PLACES) + r")\b|(?:\b(?:number|result|link|line|item|point|entry|task)|#)\s*(\d+)\b",
                   re.IGNORECASE)


def pointed_at(message, items):
    """The item the message points at by its place, or None."""
    found = PLACE.search(message)
    if not found:
        return None
    index = PLACES[found.group(1).lower()] if found.group(1) else int(found.group(2)) - 1
    return items[index] if -len(items) <= index < len(items) else None
