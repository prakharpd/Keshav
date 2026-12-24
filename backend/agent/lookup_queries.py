"""
Better search words when the first search failed or a second step is needed.
"""


from backend.agent.common import Turn, recent_context
from backend.web.text import clean_ws, clip, tokens


_REWRITE_PROMPT = (
    "A web search for the query below returned unrelated pages. Write ONE better search query "
    "(3 to 8 keywords, nouns and names, no question words like who/what/when). "
    "Reply with only the query.\n\nUser question: {question}\nFailed query: {query}"
)


def rewrite_query(turn: Turn, question: str, query: str) -> str:
    try:
        text = turn.llm.chat(
            [{"role": "user", "content": _REWRITE_PROMPT.format(question=question, query=query)}],
            temperature=0.3,
            max_tokens=40,
        )
    except Exception:
        return ""
    text = clean_ws(text.splitlines()[0] if text else "").strip("\"' ")
    return text if 2 <= len(text) <= 120 and text.lower() != query.lower() else ""


_NEXT_PROMPT = (
    "The user asked a question. What we know so far is below, but the exact fact asked for is still missing. "
    "Write ONE web search query (3 to 8 keywords: names and nouns) that would find the missing fact. "
    "Use the names in 'What we know'. Reply with only the query.\n\n"
    "Question: {question}\n\nWhat we know: {known}"
)


def next_query(turn: Turn, question: str, known: str, used: str) -> str:
    """Second hop: e.g. 'how old is the winning captain' once we learned the captain's name."""
    try:
        text = turn.llm.chat(
            [{"role": "user", "content": _NEXT_PROMPT.format(question=question, known=clip(known, 500))}],
            temperature=0.2,
            max_tokens=40,
        )
    except Exception:
        return ""
    text = clean_ws(text.splitlines()[0] if text else "").strip("\"' ")
    if not (2 <= len(text) <= 120) or text.lower() == used.lower():
        return ""
    # Names must come from the question or from what we already read. A small model may invent one.
    allowed = set(tokens(question)) | set(tokens(known)) | set(tokens(used)) | set(tokens(recent_context(turn.history)))
    invented = [t for t in tokens(text) if t not in allowed]
    return "" if len(invented) > 1 else text
