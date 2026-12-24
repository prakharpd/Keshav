"""
Deep research, the way a careful researcher works:

 1. Plan     - ask specific questions from several sides, plus one that
               looks for criticism (the answer that could prove us wrong).
 2. Gather   - for each question, read pages from DIFFERENT sites.
 3. Notes    - keep only the facts that answer the question.
 4. Check    - look for a second independent source for every fact, and
               for facts that disagree.
 5. Write    - a short report. Code adds the confidence marks, the
               disagreements, what was not found, and the sources.

The model never sees whole pages, so this works for small models too.
"""

from backend.agent.common import answer, done, thought
from backend.agent.source_book import SourceBook
from backend.agent.lookup_pages import find_hits, read_pages
from backend.agent.research_check import find_conflicts, merge_facts
from backend.agent.research_gate import is_about
from backend.agent.research_gaps import ask_for_gaps, unanswered, weak_questions
from backend.agent.research_notes import take_notes
from backend.agent.research_plan import make_questions, search_words
from backend.agent.research_report import assemble, write_findings
from backend.agent.research_topic import short_topic
from backend.web.blocked import blocked_note
from backend.web.sources import prefer_new_sites, site_key
from backend.web.text import clean_ws, host_of


def investigate(turn, topic, question, book, tried, notes, sites_used):
    """Search for one question, read pages from sites not used for it yet, take notes."""
    hits, _query = yield from find_hits(turn, question, search_words(question, topic))
    if not hits:
        return
    used = sites_used.setdefault(question, set())
    before = len(book)
    yield from read_pages(prefer_new_sites(hits, used), book, turn.profile.research_sources, tried, min_chars=700)
    fresh = book.sources[before:]
    kept = [s for s in fresh if is_about(topic, s.title, s.text)]
    if len(kept) < len(fresh):
        yield thought(f"Skipped {len(fresh) - len(kept)} page(s) that are not about {topic}.")
    book.sources[before:] = kept
    for index in range(before + 1, len(book) + 1):
        used.add(site_key(book.sources[index - 1].url))
        yield thought(f"Taking notes from {host_of(book.sources[index - 1].url)}")
        notes.extend(take_notes(turn, topic, question, book, index))


def nothing_found(book):
    reason = blocked_note(book.blocked)
    if reason:
        return "I could not collect facts on this topic. " + reason
    return "I searched and opened pages but could not collect usable facts on this topic. Try a more specific topic, or check your internet connection."


def run_research(turn, query):
    request = clean_ws(query or turn.message)
    topic = short_topic(turn, request)
    book, tried, notes, sites_used = SourceBook(), set(), [], {}

    yield thought("Step 1 of 4, plan: asking questions from several sides, including one about criticism.")
    questions = make_questions(turn, topic, request)
    yield thought("Questions: " + " | ".join(questions))

    yield thought("Step 2 of 4, gather: reading pages from different sites.")
    for number, question in enumerate(questions, start=1):
        yield thought(f"Question {number} of {len(questions)}: {question}")
        yield from investigate(turn, topic, question, book, tried, notes, sites_used)

    yield thought("Step 3 of 4, check: is every fact backed by a second, independent site?")
    for _round in range(max(1, turn.profile.research_rounds)):
        if not notes:
            break
        weak = weak_questions(questions, notes, book)[:2]
        todo = weak or ask_for_gaps(turn, topic, questions, notes)
        if not todo:
            break
        for question in todo:
            yield thought(f"Looking for another source: {question}")
            yield from investigate(turn, topic, question, book, tried, notes, sites_used)
            if question not in questions:
                questions.append(question)

    if not notes:
        yield answer(nothing_found(book))
        yield done()
        return

    yield thought(f"Step 4 of 4, write: {len(notes)} facts from {len(book)} pages.")
    groups = merge_facts(notes, book, topic)
    text = write_findings(turn, topic, questions, groups)
    conflicts = find_conflicts(notes, book, topic)
    most = 3 * turn.profile.research_questions
    report = assemble(topic, text, book, questions, groups, conflicts, unanswered(questions, notes), most)
    yield answer(report)
    yield done()
