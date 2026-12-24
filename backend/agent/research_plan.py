"""
Step 1 of research: turn the topic into a few specific questions.

A good researcher looks at a topic from several sides, and always asks the
question that could prove the first idea wrong: "who disagrees, and why?".
That last question is added by code, so no model can forget it.
"""

import re

from backend.web.text import clean_ws, clip

ANGLES = (
    "what or who it is, and where it comes from",
    "the key facts and numbers, and how it works",
    "the latest developments",
)

PLAN_SCHEMA = {
    "type": "object",
    "properties": {"questions": {"type": "array", "items": {"type": "string"}}},
    "required": ["questions"],
}

PLAN_PROMPT = (
    "You are a careful researcher. Today is {today}.\n"
    "Write {n} specific questions that together explain the topic below. "
    "Ask about these sides, one question each: {angles}. "
    "Every question must name the subject, never say 'it' or 'this'.\n\nTopic: {topic}{request}"
)


def asked(topic, request):
    return f"\nThe user asked: {request}" if request and request != topic else ""


def critic_question(topic):
    return f"What are the main criticisms, risks or disagreements about {topic}?"


def make_questions(turn, topic, request=""):
    """The model writes the open questions. Code adds the critic question last.
    `request` is what the user wrote, so an angle ("in terms of psychology") is not lost."""
    count = turn.profile.research_questions
    open_count = max(count - 1, 1)
    prompt = PLAN_PROMPT.format(today=turn.today, n=open_count, angles="; ".join(ANGLES[:open_count]), topic=topic, request=asked(topic, request))
    try:
        data = turn.llm.json([{"role": "user", "content": prompt}], PLAN_SCHEMA, max_tokens=300)
    except Exception:
        data = None
    questions = [clean_ws(q) for q in (data or {}).get("questions", []) if isinstance(q, str) and len(q) > 8]
    questions = questions[:open_count]
    if not questions:
        questions = [f"What is {topic}?", f"What are the key facts about {topic}?"][:open_count]
    return questions + [critic_question(topic)]


def search_words(question, topic):
    """A question becomes search words. The subject always stays in the words."""
    words = re.sub(r"[?\"']", "", question).strip()
    if topic.lower() not in words.lower() and len(topic.split()) <= 6:
        words = f"{topic} {words}"
    return clip(words, 110)
