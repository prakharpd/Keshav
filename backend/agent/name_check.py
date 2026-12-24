"""
Check an answer against the pages it was written from.

A small model sometimes writes a name that is in none of the pages
("Yoshihiko Anpo" for the prime minister of Japan). Code can catch that
without understanding anything: every name in the answer must also be in
the pages or in the question.
"""

import re

from backend.web.text import STOPWORDS, tokens

CAPITALIZED = re.compile(r"\b[A-Z][a-z]{2,}\b")
COMMON_CAPITALS = {
    "january", "february", "march", "april", "june", "july", "august", "september", "october",
    "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
    # words that start a sentence
    "today", "yesterday", "tomorrow", "currently", "recently", "however", "according", "also",
    "additionally", "overall", "based", "source", "sources", "note", "yes",
}
SENTENCES = re.compile(r"(?<=[.!?])\s+")


def unknown_names(answer, *texts):
    """Names in the answer that are not in any of the texts. The first word of a
    sentence is skipped: a capital letter there says nothing."""
    known = set()
    for text in texts:
        known |= set(tokens(text, keep_stopwords=True))
    skip = STOPWORDS | COMMON_CAPITALS
    # table rows are left out: their headings are words, not facts to check
    prose = [line for line in answer.split("\n") if not is_table(line)]
    sentences = [sentence for line in prose for sentence in SENTENCES.split(line)]
    inside = " ".join(sentence.split(" ", 1)[1] for sentence in sentences if " " in sentence)
    names = [w for w in CAPITALIZED.findall(inside) if w.lower() not in skip]
    return sorted({w for w in names if tokens(w, keep_stopwords=True)[0] not in known})


def is_table(line):
    return line.lstrip().startswith("|")


def without_sentences_with(answer, names):
    """Drop every sentence that uses one of the unknown names, keeping the lines as
    they were. If the first sentence (the direct answer) had to go, nothing useful
    is left, so return an empty text."""
    wanted = {n.lower() for n in names}
    lines, first = [], True
    for line in answer.split("\n"):
        if is_table(line) or not line.strip():
            lines.append(line)
            continue
        sentences = SENTENCES.split(line)
        kept = [s for s in sentences if not wanted & {w.lower() for w in re.findall(r"[A-Za-z]+", s)}]
        if first and kept[:1] != sentences[:1]:
            return ""
        first = False
        if kept:
            lines.append(" ".join(kept))
    return "\n".join(lines).strip()
