"""
Step 3: short notes from one page. Code keeps a note only when the page
really says it: the same numbers, and a sentence with most of the same words.
"""

import re
from dataclasses import dataclass

from backend.agent.date_check import unsupported_dates
from backend.web.text import clean_ws, tokens

PROMPT = ("Topic: {topic}\nQuestion: {question}\n\nText from one web page:\n{text}\n\n"
          "Write up to 4 short bullet points (start each with '- ') holding the facts from this text that help "
          "answer the question. Keep exact numbers, names and dates. Use only this text. "
          "If nothing in it helps, write NONE.")
ABOUT_THE_PAGE = re.compile(r"\b(not relevant|irrelevant|does not (mention|contain|provide|say)|the text|this text|"
                            r"no (information|mention)|the page|the article|as (mentioned|stated|noted) in|"
                            r"the author|this (book|volume)|originally published|legacy library)\b", re.I)
SHARE = 0.5  # of a note's words that one sentence of the page must hold
MOST_TEXT = 5000


@dataclass
class Note:
    source: int  # the page's number in the book
    question: str
    fact: str


def numbers(text):
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text) if len(n) > 1}


def on_the_page(fact, text):
    """True when one place on the page says what the note says, with the same numbers.
    "Kali Yuga began in 3102 BCE when he left" must not become "born in 3102 BCE"."""
    wanted, needed = set(tokens(fact)), numbers(fact)
    sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
    pairs = [" ".join(pair) for pair in zip(sentences, sentences[1:] + [""])]  # a fact may span two sentences
    return bool(wanted) and any(needed <= numbers(pair) and len(wanted & set(tokens(pair))) >= SHARE * len(wanted)
                                for pair in pairs)


def take_notes(turn, topic, question, book, number):
    text = book.passages(number, question, min(turn.limits.evidence_chars, MOST_TEXT))
    prompt = PROMPT.format(topic=topic, question=question, text=text)
    reply = turn.llm.write([{"role": "user", "content": prompt}], max_tokens=400)
    if reply.strip().upper().startswith("NONE"):
        return []
    found = []
    for line in reply.splitlines():
        if line.strip().startswith(("-", "*", "•")):
            fact = clean_ws(line.strip().lstrip("-*• "))
            if len(fact) > 12 and not ABOUT_THE_PAGE.search(fact) and on_the_page(fact, text) \
                    and not unsupported_dates(fact, text):
                found.append(Note(number, question, fact))
    return found[:4]
