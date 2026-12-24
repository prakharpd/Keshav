"""Small fixes for the search words the model picked."""

import re

from backend.agent.common import recent_context
from backend.agent.router_words import FOLLOW_UP, RECENCY
from backend.web.text import tokens


def clean_query(text):
    text = re.sub(r"\s+", " ", text or "").strip(" .,:;!?\"'")
    return text[:120]


def comes_from_message(query, turn):
    """A small model sometimes copies the keywords of an example, or of an old topic.
    Real keywords share a word with what the user said. Only a follow-up
    ("how old is he") may also use words from the chat before."""
    seen = set(tokens(turn.message))
    if FOLLOW_UP.search(turn.message):
        seen |= set(tokens(recent_context(turn.history)))
    return bool(set(tokens(query)) & seen)


def with_topic_and_year(query, turn):
    """Two cheap fixes for a search engine that cannot read minds.
    1. A follow-up like "how old is the winning captain" whose query lost its topic
       gets the topic words of the previous question ("cricket world cup").
    2. A "latest / current" question gets this year added, so old pages rank lower."""
    message = turn.message
    previous = next((m["content"] for m in reversed(turn.history) if m.get("role") == "user"), "")
    if previous and FOLLOW_UP.search(message) and len(message.split()) <= 12:
        topic = [t for t in tokens(previous) if t not in set(tokens(message))][:4]
        if topic and not (set(tokens(query)) & set(tokens(previous))):
            query = f"{query} {' '.join(topic)}".strip()
    found = re.search(r"\b(20\d\d)\b", turn.today or "")
    year = found.group(1) if found else ""
    if year and RECENCY.search(message) and not re.search(r"\b(19|20)\d\d\b", query):
        query = f"{query} {year}".strip()
    return query[:140]
