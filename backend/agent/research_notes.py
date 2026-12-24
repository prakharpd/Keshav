"""
Step 3 of research: take short notes from one page.

The model never sees a whole page. It sees the best passages and writes at
most four facts. Each fact keeps the number of the page it came from.
"""

import re
from dataclasses import dataclass

from backend.agent.date_check import unsupported_dates
from backend.web.text import clean_ws

NOTES_PROMPT = (
    "Topic: {topic}\nQuestion: {question}\n\nText from one web page:\n{text}\n\n"
    "Write up to 4 short bullet points (start each with '- ') holding the facts from this text that "
    "help answer the question. Keep exact numbers, names and dates. Use only this text. "
    "If nothing in it helps, write NONE."
)


# A small model sometimes writes about the page instead of a fact from it.
NOT_A_FACT = re.compile(
    r"\b(not relevant|irrelevant|does not (?:mention|contain|provide|say)|no (?:information|mention)|"
    r"the text (?:mentions|states|says|does|is)|this text|the page|the article|"
    r"as (?:mentioned|stated|noted) in|in the text)\b",
    re.IGNORECASE,
)


@dataclass
class Note:
    source: int  # the number of the page in the source book
    question: str
    fact: str


def take_notes(turn, topic, question, book, index):
    source = book.sources[index - 1]
    evidence = book.evidence_for(index, question, min(turn.profile.evidence_chars, 3500))
    prompt = NOTES_PROMPT.format(topic=topic, question=question, text=evidence)
    try:
        text = turn.llm.chat([{"role": "user", "content": prompt}], temperature=0.1, max_tokens=350)
    except Exception:
        return []
    if text.strip().upper().startswith("NONE"):
        return []
    facts = []
    for line in text.splitlines():
        if line.strip().startswith(("-", "*", "•")):
            fact = clean_ws(line.strip().lstrip("-*• "))
            if len(fact) > 12 and not fact.upper().startswith("NONE") and not NOT_A_FACT.search(fact) and not unsupported_dates(fact, evidence):
                facts.append(Note(index, question, fact))
    return facts[:4]
