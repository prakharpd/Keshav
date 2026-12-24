"""
Timeless 'tell me about X' from a Wikipedia extract.

Bing SERP chrome was the Tokyo failure. The 1.7B refusing for 'no live
data' was the India failure. This recipe answers from an extract that
shares the topic tokens — never a model cop-out, never Zhihu.
"""

from __future__ import annotations

import re
from typing import Any, Iterator

from backend.agent.image_reply import finish_answer
from backend.agent.live_fact_reply import _open_page, fetch_wikipedia_extract
from backend.agent.need_web import is_identity_query, is_news_query
from backend.tools.browser_page_helpers import excerpt_relevant

_NO_PAGE = "I could not find a matching overview for that."

_ENCYC_RE = re.compile(
    r"^\s*(?:please\s+)?"
    r"(?:can\s+you\s+|could\s+you\s+)?"
    r"(?:tell\s+me\s+about|describe)\s+(.+?)\s*$",
    re.IGNORECASE,
)

_SKIP_TOPICS = frozenset(
    {"you", "yourself", "me", "myself", "us", "this", "that", "it", "something"}
)


def encyclopedia_topic(text: str) -> str:
    match = _ENCYC_RE.match((text or "").strip().rstrip(" .?!"))
    if not match:
        return ""
    topic = re.sub(r"\s+", " ", match.group(1)).strip(" .,:;!?")
    if not topic or topic.lower() in _SKIP_TOPICS:
        return ""
    return topic[:80]


def is_encyclopedia_query(text: str) -> bool:
    from backend.agent.weather_reply import is_weather_query
    from backend.agent.browse_targets import shop_search_url

    message = (text or "").strip()
    if not message or is_identity_query(message) or is_news_query(message):
        return False
    if is_weather_query(message) or shop_search_url(message):
        return False
    return bool(encyclopedia_topic(message))


def iter_encyclopedia(user_message: str) -> Iterator[dict[str, Any]]:
    topic = encyclopedia_topic(user_message)
    if not topic:
        yield {"type": "answer", "text": finish_answer(_NO_PAGE)}
        yield {"type": "done"}
        return

    yield {"type": "thought", "text": f"Looking up an overview of {topic}."}
    wiki = fetch_wikipedia_extract(topic)
    url = (wiki or {}).get("url") or ""
    if url:
        yield from _open_page(url)
    extract = (wiki or {}).get("extract") or ""
    if extract and excerpt_relevant(extract, topic):
        title = (wiki or {}).get("title") or topic
        text = f"**{title}**\n{extract}"
        yield {"type": "answer", "text": finish_answer(text)}
        yield {"type": "done"}
        return
    yield {"type": "answer", "text": finish_answer(_NO_PAGE)}
    yield {"type": "done"}
