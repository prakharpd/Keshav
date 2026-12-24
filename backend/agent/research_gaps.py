"""
Step 4 of research (part two): what is still weak or missing?

A claim that only one site makes is not yet checked. A careful researcher
goes looking for a second, independent source before trusting it.
"""

from backend.agent.research_check import site_of
from backend.web.text import clean_ws, clip

GAP_SCHEMA = {
    "type": "object",
    "properties": {"missing": {"type": "array", "items": {"type": "string"}}},
    "required": ["missing"],
}
GAP_PROMPT = (
    "Topic: {topic}\n\nQuestions:\n{questions}\n\nNotes collected so far:\n{notes}\n\n"
    "What important facts are still missing? "
    "Give up to 2 web search queries (3 to 8 keywords each) that would fill the gaps. "
    "If the notes already cover the topic well, return an empty list."
)


def weak_questions(questions, notes, book):
    """Questions that fewer than two independent sites answered."""
    return [q for q in questions if len({site_of(n, book) for n in notes if n.question == q}) < 2]


def unanswered(questions, notes):
    return [q for q in questions if not any(n.question == q for n in notes)]


def ask_for_gaps(turn, topic, questions, notes):
    listing = "\n".join(f"- {q}" for q in questions)
    facts = clip("\n".join(f"[{n.source}] {n.fact}" for n in notes), 3500)
    prompt = GAP_PROMPT.format(topic=topic, questions=listing, notes=facts)
    try:
        data = turn.llm.json([{"role": "user", "content": prompt}], GAP_SCHEMA, max_tokens=200)
    except Exception:
        return []
    found = (data or {}).get("missing", [])
    return [clean_ws(g) for g in found if isinstance(g, str) and len(g) > 6][:2]
