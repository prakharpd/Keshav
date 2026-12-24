"""
Step 4 of research: check the notes against each other.

This is plain code, so it works the same for every model.
 - Facts that say the same thing are merged and keep ALL their sources.
 - A fact is "confirmed" when independent sites say it. Ten copies of one
   text are one site, not ten proofs.
 - Two facts about the same thing with different numbers are a conflict.
"""

import re

from backend.web.sources import site_key
from backend.web.text import tokens

SHARED_WORDS = 3  # words two facts must share to be about the same thing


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
            if j not in used and same_thing(note.fact, other.fact, ignore) and not clash(note.fact, other.fact):
                members.append(other)
                used.add(j)
        sites = {site_of(m, book) for m in members}
        cites = sorted({m.source for m in members})
        groups.append((cites, note.fact, len(sites)))
    return sorted(groups, key=lambda g: -g[2])


def find_conflicts(notes, book, topic="", limit=3):
    """Pairs of notes from different sites about the same thing that give different numbers.
    A fact is shown once, even when it clashes with several others."""
    ignore = set(tokens(topic))
    pairs, shown = [], set()
    for i, a in enumerate(notes):
        for b in notes[i + 1:]:
            if site_of(a, book) == site_of(b, book) or not same_thing(a.fact, b.fact, ignore) or not clash(a.fact, b.fact):
                continue
            if a.fact not in shown and b.fact not in shown:
                pairs.append((a, b))
                shown.update((a.fact, b.fact))
    return pairs[:limit]
