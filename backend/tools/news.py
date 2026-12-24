"""
News questions: this month's stories. A small model summarises them badly, so
code lists them. A bigger one gets them as evidence.
"""

from backend.tools.base import Result
from backend.web.engine_other import from_news
from backend.web.text import host_of

EXTRA_STORIES = 3


def news_result(topic, turn):
    """A result built from this month's stories, or None when there are none."""
    hits = from_news(topic)[:turn.limits.pages + EXTRA_STORIES]
    if not hits:
        return None
    trace = f"Searched the news for “{topic}”: {len(hits)} stories"
    listed = [(hit.title, hit.url) for hit in hits]
    if turn.limits.tier == "small":
        rows = [f"{i}. [{hit.title}]({hit.url}) — {hit.snippet.split(':')[0]}, {host_of(hit.url)}"
                for i, hit in enumerate(hits, 1)]
        return Result(trace, reply=f"Recent news about {topic}:\n\n" + "\n".join(rows), listed=listed)
    stories = [f"[{turn.add_source(hit.title, hit.url)}] {hit.title}\n{hit.snippet}" for hit in hits]
    return Result(trace, evidence="News stories of this month:\n" + "\n".join(stories), listed=listed)
