"""
Research the way a careful researcher works: plan questions, read pages from
different sites, note only what the pages say, look for a second source, then
write. The model never sees whole pages, so this works for small models too.
"""

import re

from backend import config
from backend.agent import events
from backend.research.book import Book
from backend.research.gather import SITES_WANTED, gather, gather_papers
from backend.research.plan import make_questions, short_topic
from backend.research.report import assemble
from backend.research.study import second_look
from backend.web.blocked import blocked_note

FOLDER = config.SUPPORT_DIR / "research"


def research(turn):
    topic = short_topic(turn, turn.message)
    book, notes, asked = Book(), [], set()
    yield events.thought("Step 1 of 4, plan: questions from several sides, including criticism.")
    questions = make_questions(turn, topic, turn.message)
    yield events.thought("Questions: " + " | ".join(questions))
    yield events.thought(f"Step 2 of 4, browse and take notes: until {SITES_WANTED} different websites gave facts.")
    yield from gather(turn, topic, questions, book, notes, asked)
    if not turn.stop.is_set():
        gather_papers(turn, topic, questions, book, notes, asked)
        yield events.thought(f"Step 3 of 4, check: {len(notes)} facts from {len(book)} pages.")
        yield from second_look(turn, topic, questions, book, notes, asked)
    if turn.stop.is_set():
        yield from finish(turn, "Stopped.", book)
        return
    if not notes:
        yield from finish(turn, "I could not collect facts on this topic. " + blocked_note(book.blocked), book)
        return
    yield events.thought(f"Step 4 of 4, write: {len(notes)} facts from {len(book)} pages.")
    report = assemble(turn, topic, book, questions, notes, SITES_WANTED)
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
