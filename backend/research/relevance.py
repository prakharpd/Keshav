"""
Is a page really about the research topic?

Pages that only share a few words with the topic ("solid", "state" in an
article about garbage, or another manga for "the manga Attack on Titan")
must not give facts.
"""

import math
import re
from collections import Counter

from backend.web.text import tokens


# words that say what is wanted about a subject, or how it is addressed, but are not the subject
NOT_THE_SUBJECT = set(tokens("history story biography life facts information details overview introduction "
                             "meaning summary analysis research report guide explained complete full "
                             "bhagwan bhagavan lord shri shree sri mr mrs dr sir"))


def subject_of(topic):
    """"History of Bhagwan Krishna" -> "Krishna". A page about Krishna rarely says "Bhagwan"."""
    words = [word for word in topic.split() if not set(tokens(word)) <= NOT_THE_SUBJECT]
    return " ".join(words) or topic


def name_words(topic):
    """Words written with a capital letter, when there are two or more ("Attack", "Titan").
    One capital word may only start the sentence, so it is not a name."""
    capitals = re.findall(r"\b[A-Z][a-zA-Z]+", topic)
    return set(tokens(" ".join(capitals))) if len(capitals) >= 2 else set()


def phrase_count(wanted, page):
    """How many times the topic's words stand next to each other in the page."""
    size = len(wanted)
    return sum(1 for i in range(len(page) - size + 1) if page[i:i + size] == wanted)


def is_about(topic, title, text):
    """A page counts only when it is really about the topic, not when it
    just shares a few of its words ("solid state" + "batteries" in an article about garbage).
    A page about "Attack on Titan" may never write "psychological analysis" as one phrase,
    so it is enough when 60% of the topic words are said twice, including the longest
    word (usually the rarest: "batteries" in "solid state batteries")."""
    wanted = tokens(topic)
    if not wanted:
        return True
    page = tokens(f"{title} {text}")
    if len(wanted) == 1:
        return page.count(wanted[0]) >= 3 or wanted[0] in tokens(title)
    if set(wanted) <= set(tokens(title)) or phrase_count(wanted, page) >= 2:
        return True
    counts = Counter(word[:5] for word in page)  # five letters: "psychology" matches "psychological"
    words = set(wanted)
    said = {word for word in words if counts[word[:5]] >= 2}
    return name_words(topic) <= said and max(words, key=len) in said and len(said) >= math.ceil(0.6 * len(words))
