"""
Pick the few passages that answer the question.

A page can be 20,000 characters but a small model can only read a little.
So: cut pages into passages, score each one against the question (BM25),
and keep the best ones, spread across sources.
"""


import math
from collections import Counter

from backend.web.passages import Passage, split_passages
from backend.web.text import clip, tokens

# Words that point at who or what holds a post right now.
NOW_WORDS = {"incumbent", "currently", "succeeded", "appointed", "elected", "assumed"}


def bm25_scores(passages: list[str], query: str) -> list[float]:
    query_terms = list(dict.fromkeys(tokens(query)))
    docs = [Counter(tokens(p)) for p in passages]
    lengths = [sum(d.values()) or 1 for d in docs]
    average = (sum(lengths) / len(lengths)) if lengths else 1.0
    count = len(docs)
    scores: list[float] = []
    for doc, length in zip(docs, lengths):
        score = 0.0
        for term in query_terms:
            frequency = doc.get(term, 0)
            if not frequency:
                continue
            containing = sum(1 for d in docs if term in d)
            idf = math.log(1 + (count - containing + 0.5) / (containing + 0.5))
            score += idf * (frequency * 2.2) / (frequency + 1.2 * (0.25 + 0.75 * length / average))
        scores.append(score)
    return scores


def freshness_bonus(piece, years):
    """For "who is the current ..." questions: a passage that names this year or last year
    (or says someone "succeeded" someone) is more likely to hold the answer."""
    found = set(tokens(piece, keep_stopwords=True))
    return (1.0 if found & set(years) else 0.0) + (0.5 if found & NOW_WORDS else 0.0)


def select_evidence(pages, query, budget_chars, per_source_share=0.6, recent_years=()):
    """pages: [(source label, text)]. Returns the chosen passages, grouped by source in reading order."""
    candidates: list[Passage] = []
    for number, (_label, text) in enumerate(pages, start=1):
        pieces = split_passages(text)
        if not pieces:
            continue
        scores = bm25_scores(pieces, query)
        for index, (piece, score) in enumerate(zip(pieces, scores)):
            lead_bonus = 0.6 if index == 0 else (0.25 if index < 3 else 0.0)  # leads often hold the answer
            bonus = freshness_bonus(piece, recent_years) if recent_years else 0.0
            candidates.append(Passage(number, index, piece, score + lead_bonus + bonus))

    candidates.sort(key=lambda p: -p.score)
    chosen: list[Passage] = []
    used = 0
    per_source: Counter = Counter()
    cap = max(int(budget_chars * per_source_share), 400)
    for passage in candidates:
        size = len(passage.text) + 4
        if used + size > budget_chars:
            continue
        if per_source[passage.source] + size > cap and len(pages) > 1:
            continue
        chosen.append(passage)
        used += size
        per_source[passage.source] += size
    chosen.sort(key=lambda p: (p.source, p.index))
    return chosen


def format_evidence(passages: list[Passage], labels: list[str]) -> str:
    """'[1] Title (host)' headers followed by that source's chosen passages."""
    blocks: list[str] = []
    current = 0
    for passage in passages:
        if passage.source != current:
            current = passage.source
            blocks.append(f"[{current}] {clip(labels[current - 1], 110)}")
        blocks.append(passage.text)
    return "\n".join(blocks)
