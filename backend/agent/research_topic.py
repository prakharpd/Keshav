"""
Name the subject of a research request in a few words.

"In terms of human psychology analyze the manga namely Attack on Titan" is a
request, not a topic. The search words, the questions and the check that a
page is really about the topic all work better with a short subject.
Code checks the model's answer: it may only use words the user wrote.
"""

import re

from backend.web.text import clean_ws, tokens

SHORT_ENOUGH = 6  # words
ORDER_WORDS = {"analyze", "analyse", "explain", "describe", "research", "namely", "please", "detail", "detailed", "deeply"}
TOPIC_SCHEMA = {"type": "object", "properties": {"topic": {"type": "string"}}, "required": ["topic"]}
TOPIC_PROMPT = (
    "Below is a request. Write the subject of the request in 2 to 6 words, "
    "using only the request's own words (names exactly as written). "
    "Leave out words that only give an order, like analyze, explain, tell me, research.\n\n"
    "Request: {message}"
)


def names_in(message):
    """Words written with a capital letter, except the one that starts the message ("Attack", "Titan")."""
    return {m.group(0).lower() for m in re.finditer(r"\b[A-Z][a-zA-Z]+", message) if m.start() > 0}


def uses_only_the_users_words(topic, message):
    """The model may drop filler words, but it may not bring in a subject of its own,
    and it may not drop a name: "human psychology" alone would lose "Attack on Titan"."""
    wanted, said = tokens(topic), set(tokens(message))
    if not wanted or sum(1 for word in wanted if word in said) < 0.6 * len(wanted):
        return False
    return {name for name in names_in(message) if name in said} <= set(wanted)


def short_topic(turn, message):
    message = clean_ws(message)
    if len(message.split()) <= SHORT_ENOUGH:
        return message
    try:
        data = turn.llm.json([{"role": "user", "content": TOPIC_PROMPT.format(message=message)}], TOPIC_SCHEMA, max_tokens=60)
    except Exception:
        return message
    topic = clean_ws(str((data or {}).get("topic") or "")).strip(" .\"'")
    if 1 <= len(topic.split()) <= 8 and uses_only_the_users_words(topic, message):
        return without_order_words(topic)
    return message


def without_order_words(topic):
    kept = [word for word in topic.split() if word.lower() not in ORDER_WORDS]
    return " ".join(kept) or topic
