"""
Taking notes. Every page is asked a few of the questions. A question that
only one site answered is then asked of the other pages as well.
"""

from backend.agent import events
from backend.research.gaps import weak_questions
from backend.research.notes import take_notes

QUESTIONS_PER_PAGE = 3
MOST_WEAK = 3  # questions that get a second look


def questions_for(number, questions):
    """Which questions this page is asked. They take turns, so each gets several pages."""
    count = min(QUESTIONS_PER_PAGE, len(questions))
    return [questions[(number + step) % len(questions)] for step in range(count)]


def study_page(turn, topic, questions, book, number, asked):
    """The facts found on one page."""
    found = []
    for question in questions_for(number, questions):
        if turn.stop.is_set():
            break
        asked.add((number, question))
        found += take_notes(turn, topic, question, book, number)
    return found


def second_look(turn, topic, questions, book, notes, asked):
    """Yields progress and adds what the other pages say about thin questions."""
    for question in weak_questions(questions, notes, book)[:MOST_WEAK]:
        yield events.thought(f"Looking again, only one source so far: {question}")
        for number in range(1, len(book) + 1):
            if turn.stop.is_set():
                return
            if (number, question) not in asked:
                asked.add((number, question))
                notes.extend(take_notes(turn, topic, question, book, number))
