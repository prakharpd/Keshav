"""
Order search results: pages that match the question and come from better
sites go first. Also notices when a whole result list is off topic.
"""


from backend.web.hit import Hit
from backend.web.sources import SCORES, kind_of
from backend.web.text import tokens


def authority(url):
    return SCORES[kind_of(url)]


def relevance(hit: Hit, query: str) -> float:
    """Share of the query's meaningful words that show up in the title/snippet/url."""
    wanted = set(tokens(query))
    if not wanted:
        return 0.0
    have = set(tokens(hit.title + " " + hit.snippet + " " + hit.url.replace("-", " ").replace("/", " ")))
    return len(wanted & have) / len(wanted)


def rank_hits(hits: list[Hit], query: str) -> list[Hit]:
    scored = []
    for position, hit in enumerate(hits):
        score = 2.0 * relevance(hit, query) + 0.5 * authority(hit.url) - 0.08 * position
        scored.append((score, position, hit))
    scored.sort(key=lambda row: (-row[0], row[1]))
    return [hit for _score, _pos, hit in scored]


def results_look_off_topic(hits: list[Hit], query: str) -> bool:
    """True when even the best result barely matches the query (e.g. 'won' → Korean currency)."""
    if not hits:
        return True
    best = max(relevance(hit, query) for hit in hits[:5])
    return best < 0.5
