"""Step 4: which questions have only one site behind them, or none?"""

from backend.research.check import site_of


def weak_questions(questions, notes, book):
    """Questions that fewer than two independent sites answered."""
    return [q for q in questions if len({site_of(n, book) for n in notes if n.question == q}) < 2]


def unanswered(questions, notes):
    return [q for q in questions if not any(n.question == q for n in notes)]
