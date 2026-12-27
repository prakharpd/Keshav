"""
Step 4 of research: check the notes against each other.

This is plain code, so it works the same for every model.
 - Facts that say the same thing are merged and keep ALL their sources.
 - A fact is "confirmed" when independent sites say it. Ten copies of one
   text are one site, not ten proofs.
 - Two facts about the same thing with different numbers are a conflict.
"""

import re

from backend.research.relevance import subject_of
from backend.web.sources import site_key
from backend.web.text import tokens

SHARED_WORDS = 3  # words two facts must share to be about the same thing
REPEAT = 0.7  # of a fact's words: with this many already said, it is said again
ONCE = {"born", "died", "founded"}  # things that happen to a subject one time


def numbers_in(text):
    """Numbers with two or more digits (years, amounts). Commas are ignored."""
    found = (n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text))
    return {n for n in found if len(n.replace(".", "")) >= 2}


def words_in(text, ignore=()):
    return {w for w in tokens(text) if len(w) > 3 and not w.isdigit() and w not in ignore}


def same_thing(a, b, ignore=()):
    """The words of the topic itself ("solid state batteries") are in every fact, so they do not count."""
    first, second = words_in(a, ignore), words_in(b, ignore)
    shared = first & second
    return len(shared) >= SHARED_WORDS and len(shared) >= 0.4 * min(len(first), len(second))


def clash(a, b):
    """Both facts give numbers and they have none in common."""
    first, second = numbers_in(a), numbers_in(b)
    return bool(first) and bool(second) and not (first & second)


def repeats(fact, shown, ignore=()):
    """True when a fact already shown says nearly all of this one. Two shared words prove
    nothing: "Kamsa killed the sons" does not say "Krishna killed Kamsa"."""
    words, figures = words_in(fact, ignore), numbers_in(fact)
    for other in shown:
        shared = len(words & words_in(other, ignore))
        nearly_all = shared >= SHARED_WORDS and shared >= REPEAT * len(words)
        if fact.lower() == other or (nearly_all and figures <= numbers_in(other)):
            return True
    return False


def same_event(a, b, subject):
    """Both say when the subject was born (or died, or was founded), however they word it."""
    first, second = set(tokens(a)), set(tokens(b))
    return bool(first & second & ONCE) and subject <= first and subject <= second


def site_of(note, book):
    return site_key(book.sources[note.source - 1].url)


def merge_facts(notes, book, topic=""):
    """Returns a list of (cites, fact, sites). Facts backed by more independent sites come first."""
    ignore = set(tokens(topic))
    used = set()
    groups = []
    for i, note in enumerate(notes):
        if i in used:
            continue
        members = [note]
        for j in range(i + 1, len(notes)):
            other = notes[j]
            said = numbers_in(note.fact) <= numbers_in(other.fact)  # it gives these numbers too
            if j not in used and said and same_thing(note.fact, other.fact, ignore):
                members.append(other)
                used.add(j)
        sites = {site_of(m, book) for m in members}
        cites = sorted({m.source for m in members})
        groups.append((cites, note.fact, len(sites)))
    return sorted(groups, key=lambda g: -g[2])


def find_conflicts(notes, book, topic="", limit=3):
    """Pairs of notes from different sites about the same thing that give different numbers.
    A fact is shown once, even when it clashes with several others."""
    ignore, subject = set(tokens(topic)), set(tokens(subject_of(topic)))
    pairs, shown, clashes = [], set(), set()
    for i, a in enumerate(notes):
        for b in notes[i + 1:]:
            alike = same_thing(a.fact, b.fact, ignore) or same_event(a.fact, b.fact, subject)
            if site_of(a, book) == site_of(b, book) or not alike or not clash(a.fact, b.fact):
                continue
            figures = frozenset((frozenset(numbers_in(a.fact)), frozenset(numbers_in(b.fact))))
            if a.fact not in shown and b.fact not in shown and figures not in clashes:
                clashes.add(figures)
                pairs.append((a, b))
                shown.update((a.fact, b.fact))
    return pairs[:limit]
