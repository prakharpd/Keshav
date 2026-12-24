"""
Answer a question from web pages, with numbered sources.

The model only writes sentences from the evidence it is given. The list of
sources at the bottom is built by code from the real pages, so a link can
never be invented.
"""

import re

from backend.agent.answer_repair import repair_answer
from backend.agent.current_facts import asks_for_current, picked_older, recent_years, with_newest_lines
from backend.agent.source_book import SourceBook
from backend.web.text import clip

_GROUNDED_SYSTEM = """\
You answer the user's question using ONLY the numbered sources given. Today is {today}.
Rules:
- Start with the direct answer in one or two plain sentences. Then add only useful detail.
- Put the source number in square brackets after each fact, like [1] or [2].
- Use exact names, numbers and dates from the sources. Never add facts that are not there.
- Say exactly which event, edition, year or date your answer is about (for example "the 2023 final"), and if the user asked for the latest or current one, use the newest one in the sources.
- If the question needs a number (age, price, date, count) and the sources give a birth date or other base facts, work it out using today's date and show the result.
- If the sources do not contain the answer, say clearly what is missing. Do not guess.
- Write a date only if it is written in the sources. If the sources give no date, say the date is not given.
- If sources disagree, say so and name both.
- Ignore menus, ads and unrelated text. Keep it short."""

_INSUFFICIENT = re.compile(
    r"(do(?:es)? not (?:contain|mention|provide|include|say|specify|have)|"
    r"(?:no|not enough|insufficient) (?:relevant )?(?:information|details|data)|"
    r"cannot (?:find|determine|confirm)|can(?:'|no)t (?:find|determine|confirm)|"
    r"(?:is|are) not (?:mentioned|available|stated|specified)|unable to (?:find|determine)|"
    r"sources? (?:do(?:es)?n'?t|do(?:es)? not))",
    re.IGNORECASE,
)


def answer_from_sources(turn, question, book, search_query):
    years = recent_years(turn.today) if asks_for_current(question) else ()
    evidence = book.evidence(search_query or question, turn.profile.evidence_chars, years)
    evidence, note, newest = with_newest_lines(book.full_text(), evidence, question, turn.today)
    messages = grounded_messages(turn, question, note, evidence)
    text = turn.llm.chat(messages, temperature=0.2, max_tokens=turn.profile.answer_tokens)
    if newest and picked_older(text, newest[0]):  # show the model only the newest lines
        evidence = newest[1]
        messages = grounded_messages(turn, question, note, evidence)
        text = turn.llm.chat(messages, temperature=0.2, max_tokens=turn.profile.answer_tokens)
    return repair_answer(turn, messages, text, evidence, question)  # names and dates must be in the pages


def grounded_messages(turn, question, note, evidence):
    return [
        {"role": "system", "content": _GROUNDED_SYSTEM.format(today=turn.today)},
        {"role": "user", "content": f"Question: {question}{note}\n\nSources:\n{evidence}"},
    ]


_NEEDS_NUMBER = re.compile(
    r"\b(how\s+(?:old|many|much|tall|long|big|far|fast|heavy|high|large|deep)|"
    r"what\s+(?:is|was)\s+the\s+(?:age|price|cost|height|population|distance|score|speed|weight)|"
    r"\bage\b|\bprice\b|\bcost\b|when\s+(?:was|did|is|will)|what\s+(?:year|date))\b",
    re.IGNORECASE,
)


def looks_insufficient(text: str, question: str = "") -> bool:
    """True when the answer says it has no answer, or a how-many/how-old/when question got no number."""
    text = text or ""
    if _INSUFFICIENT.search(text) or len(text.strip()) < 12:
        return True
    if question and _NEEDS_NUMBER.search(question):
        body = re.sub(r"\[\d{1,2}\]", "", text)  # [2] is a source mark, not a fact
        return not re.search(r"\d", body)
    return False


def clean_citations(text: str, count: int) -> str:
    """Drop [n] marks that point at a source that does not exist."""
    return re.sub(
        r"\s?\[(\d{1,2})\]",
        lambda m: m.group(0) if 1 <= int(m.group(1)) <= count else "",
        text or "",
    )


def sources_block(text: str, book: SourceBook) -> str:
    """Markdown list of the sources the answer used (all of them if it cited none)."""
    cited = sorted({int(n) for n in re.findall(r"\[(\d{1,2})\]", text or "") if 1 <= int(n) <= len(book)})
    numbers = cited or list(range(1, len(book) + 1))
    lines = [f"- [{n}] [{clip(book.sources[n - 1].title or book.sources[n - 1].url, 80)}]({book.sources[n - 1].url})" for n in numbers]
    return "**Sources**\n" + "\n".join(lines) if lines else ""


_ECHOED_SOURCE = re.compile(r"^\s*\[\d{1,2}\]\s.*\([\w.-]+\.[a-z]{2,}\)\s*$", re.MULTILINE)


def finish(text: str, book: SourceBook) -> str:
    # Some models copy the numbered source list from the prompt. We add the real one below.
    text = clean_citations(_ECHOED_SOURCE.sub("", text).strip(), len(book))
    block = sources_block(text, book)
    return f"{text}\n\n{block}" if block else text
