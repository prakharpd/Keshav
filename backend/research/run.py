"""
Research the way a careful researcher works: plan questions, read pages from
different sites, note only what the pages say, look for a second source, then
write. The model never sees whole pages, so this works for small models too.
"""

import re

from backend import config
from backend.agent import events
from backend.research.book import Book
from backend.research.check import find_conflicts, merge_facts
from backend.research.gaps import unanswered, weak_questions
from backend.research.gather import gather, gather_papers
from backend.research.notes import take_notes
from backend.research.plan import make_questions, short_topic
from backend.research.report import assemble
from backend.web.blocked import blocked_note

FOLDER = config.SUPPORT_DIR / "research"
MOST_WEAK = 2  # questions that get a second search


def study(turn, topic, question, numbers, book, notes):
    for number in numbers:
        if turn.stop.is_set():
            return
        yield events.thought(f"Taking notes from page {number}: {book.sources[number - 1].title[:60]}")
        notes.extend(take_notes(turn, topic, question, book, number))


def research(turn):
    topic = short_topic(turn, turn.message)
    book, tried, notes, sites = Book(), set(), [], {}
    yield events.thought("Step 1 of 4, plan: questions from several sides, including criticism.")
    questions = make_questions(turn, topic, turn.message)
    yield events.thought("Questions: " + " | ".join(questions))
    yield events.thought("Step 2 of 4, gather and note: pages from different sites.")
    for place, question in enumerate(questions):
        if turn.stop.is_set():
            break
        numbers = yield from gather(turn, topic, question, book, tried, sites)
        if place == 1:
            numbers += gather_papers(topic, book)
        yield from study(turn, topic, question, numbers, book, notes)
    yield events.thought("Step 3 of 4, check: is each question backed by two independent sites?")
    for question in weak_questions(questions, notes, book)[:MOST_WEAK]:
        if turn.stop.is_set():
            break
        numbers = yield from gather(turn, topic, question, book, tried, sites)
        yield from study(turn, topic, question, numbers, book, notes)
    if turn.stop.is_set():
        yield from finish(turn, "Stopped.", book)
        return
    if not notes:
        yield from finish(turn, "I could not collect facts on this topic. " + blocked_note(book.blocked), book)
        return
    yield events.thought(f"Step 4 of 4, write: {len(notes)} facts from {len(book)} pages.")
    report = assemble(turn, topic, book, questions, merge_facts(notes, book, topic),
                      find_conflicts(notes, book, topic), unanswered(questions, notes))
    yield from finish(turn, report, book, save(topic, report))


def save(topic, report):
    FOLDER.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")[:60] or "report"
    path = FOLDER / f"{name}.md"
    path.write_text(report, encoding="utf-8")
    return path


def finish(turn, report, book, path=None):
    files = []
    if path and config.WORKSPACE in path.parents:
        files = [path.relative_to(config.WORKSPACE).as_posix()]
    note = f"\n\nSaved to `{files[0]}`." if files else ""
    yield events.answer(report + note)
    turn.session.add(turn.message, report, [(s.title, s.url) for s in book.sources], files=files)
