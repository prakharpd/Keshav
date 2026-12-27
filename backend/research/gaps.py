"""
Step 4: what belongs under each question, and which questions have only one
site behind them, or none. The last question is the one that asks for criticism.
"""

import re

from backend.research.check import site_of

OTHER = "More facts"
DISPUTE = (r"critic(?!al\b)|critical of|disput|debat|disagree|controvers|contradict|"
           r"inconsisten|discrepan|doubt|skeptic|sceptic")  # always a disagreement
PROBLEM = (r"question|argu|reject|however|although|though|risk|problem|limit|concern|"
           r"drawback|challeng|disadvantag|fail")  # counts only as an answer about criticism
DISPUTED = re.compile(rf"\b({DISPUTE})", re.I)
DOWNSIDE = re.compile(rf"\b({DISPUTE}|{PROBLEM})", re.I)


def answers(note, question, questions):
    """A small model answers the criticism question with any fact, so only facts that sound
    like a disagreement count as an answer to it."""
    if note.question != question:
        return False
    return question != questions[-1] or len(questions) == 1 or bool(DOWNSIDE.search(note.fact))


def listed_under(questions, notes):
    """{fact: the heading it is listed under}. A dispute goes under criticism, whoever found it."""
    headings = {}
    for note in notes:
        own = note.question if answers(note, note.question, questions) else OTHER
        headings.setdefault(note.fact, questions[-1] if DISPUTED.search(note.fact) else own)
    return headings


def weak_questions(questions, notes, book):
    """Questions that fewer than two independent sites answered."""
    return [q for q in questions if len({site_of(n, book) for n in notes if n.question == q}) < 2]


def unanswered(questions, notes):
    listed = set(listed_under(questions, notes).values())
    return [q for q in questions if q not in listed and not any(answers(n, q, questions) for n in notes)]
