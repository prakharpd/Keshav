"""
Step 1: name the subject, then ask specific questions from several sides.
The last one looks for criticism: the answer that could prove us wrong.
"""

import re

from backend.web.text import clean_ws, clip, tokens

SHORT_ENOUGH = 6  # words
ORDER_WORDS = {"analyze", "analyse", "explain", "describe", "research", "namely", "please", "detail", "detailed", "deeply"}
ANGLES = ("what or who it is, in plain words", "its story or how it works, step by step",
          "the key facts, names and numbers", "what experts, historians or studies say about it",
          "why it matters today")
TOPIC_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["topic"],
                "properties": {"topic": {"type": "string"}}}
TOPIC_PROMPT = ("Below is a request. Write the subject of the request in 2 to 6 words, using only the request's "
                "own words (names exactly as written). Leave out words that only give an order, like analyze, "
                "explain, tell me, research.\n\nRequest: {message}")
PLAN_PROMPT = ("You are a careful researcher. Today is {today}.\nWrite {count} specific questions that together "
               "explain the topic below. Ask about these sides, one question each: {angles}. "
               "Every question must name the subject, never say 'it' or 'this'.\n\nTopic: {topic}\n"
               "The user asked: {request}")


def keeps_the_subject(topic, message):
    """The model may drop filler words, but not bring its own subject or lose a name."""
    wanted, said = tokens(topic), set(tokens(message))
    if not wanted or sum(word in said for word in wanted) < 0.6 * len(wanted):
        return False
    names = {m.group(0).lower() for m in re.finditer(r"\b[A-Z][a-zA-Z]+", message) if m.start() > 0}
    return {name for name in names if name in said} <= set(wanted)


def short_topic(turn, message):
    message = clean_ws(message)
    if len(message.split()) <= SHORT_ENOUGH:
        return message
    ask = [{"role": "user", "content": TOPIC_PROMPT.format(message=message)}]
    topic = clean_ws(str(turn.llm.choose(ask, TOPIC_SCHEMA, max_tokens=60).get("topic", ""))).strip(" .\"'")
    if 1 <= len(topic.split()) <= 8 and keeps_the_subject(topic, message):
        return " ".join(word for word in topic.split() if word.lower() not in ORDER_WORDS) or message
    return message


def plan_schema(count):
    """One key per question. Small models often return an empty list, but they fill in keys."""
    keys = [f"question_{number}" for number in range(1, count + 1)]
    return {"type": "object", "additionalProperties": False, "required": keys,
            "properties": {key: {"type": "string"} for key in keys}}


def make_questions(turn, topic, request):
    count = max(turn.limits.questions - 1, 1)
    prompt = PLAN_PROMPT.format(today=turn.today, count=count, angles="; ".join(ANGLES[:count]),
                                topic=topic, request=request)
    found = turn.llm.choose([{"role": "user", "content": prompt}], plan_schema(count), max_tokens=400).values()
    questions = [clean_ws(q) for q in found if isinstance(q, str) and len(q) > 8][:count]
    if not questions:
        questions = [f"What is {topic}?", f"What are the key facts about {topic}?"][:count]
    return questions + [f"What are the main criticisms or disagreements about {topic}?"]


def search_words(question, topic):
    """A question becomes search words. The subject always stays in them."""
    words = re.sub(r"[?\"']", "", question).strip()
    if topic.lower() not in words.lower() and len(topic.split()) <= 6:
        words = f"{topic} {words}"
    return clip(words, 110)
