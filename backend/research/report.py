"""
Step 5: write the report. The model writes the bottom line and the key
findings from the checked notes. Code writes what it can be trusted with:
confidence marks, disagreements, gaps and the source list.
"""

import re

from backend.research.bullets import add_badges, rank_bullets
from backend.research.check import find_conflicts, merge_facts, repeats
from backend.research.gaps import OTHER, listed_under, unanswered
from backend.web.sources import kind_of, site_key
from backend.web.text import clip, tokens

PROMPT = """\
Write a short research report on: {topic}
Today is {today}. Use ONLY the notes below. Each note starts with its source numbers. After every fact put those numbers in square brackets, like [2] or [1][3].
Use exactly these markdown headings:
## Bottom line
(2 to 3 plain sentences that answer the topic)
## Key findings
(5 to 8 bullet points, each starting with "- ", each with its source numbers)
Do not invent anything. Do not write a sources list.

Questions that were asked:
{questions}

Notes (the facts backed by the most independent sites come first):
{notes}"""
MOST_PER_QUESTION = 15
SUMMARY_FACTS = 4
KINDS = {"official": "official or academic", "reference": "reference", "news": "news",
         "web": "general web", "weak": "low reliability"}


def write_findings(turn, topic, questions, groups):
    notes = "\n".join("".join(f"[{n}]" for n in cites) + " " + fact for cites, fact, _sites in groups)
    prompt = PROMPT.format(topic=topic, today=turn.today, notes=clip(notes, turn.limits.evidence_chars),
                           questions="\n".join(f"- {q}" for q in questions))
    return turn.llm.write([{"role": "user", "content": prompt}], max_tokens=turn.limits.answer_tokens * 2).strip()


def disagreements(conflicts):
    if not conflicts:
        return "## Where sources disagree\nNo conflict found between the pages that were read."
    lines = [f"- [{a.source}] says: {clip(a.fact, 160)}\n  [{b.source}] says: {clip(b.fact, 160)}"
             for a, b in conflicts]
    return "## Where sources disagree\n" + "\n".join(lines)


def source_lines(book):
    """Every website that was read: each one gave at least one fact."""
    lines = []
    for number, source in enumerate(book.sources, 1):
        lines.append(f"- [{number}] [{clip(source.title or source.url, 80)}]({source.url}) ({KINDS[kind_of(source.url)]})")
    return "**Sources**\n" + "\n".join(lines)


def overview(topic, book, questions, notes, shown):
    """The summary for a small model, which adds things that are on no page: the facts about
    "what it is" that the most sites agree on, word for word."""
    first = [note for note in notes if note.question == questions[0]] or notes
    sentences = []
    for cites, fact, _sites in merge_facts(first, book, topic)[:SUMMARY_FACTS]:
        shown.add(fact.lower())
        sentences.append(f"{fact.rstrip('.')} " + "".join(f"[{number}]" for number in cites) + ".")
    return "## Bottom line\n" + " ".join(sentences)


def details(topic, book, questions, notes, shown):
    """Every checked fact under its question. Code writes this, so nothing is added or lost."""
    ignore, asked_by, parts = set(tokens(topic)), listed_under(questions, notes), []
    groups = merge_facts(notes, book, topic)  # all pages together, so a fact gets every source
    for question in [*questions[:-1], OTHER, questions[-1]]:
        lines = []
        for cites, fact, _sites in groups:
            if asked_by[fact] != question or len(lines) == MOST_PER_QUESTION or repeats(fact, shown, ignore):
                continue
            shown.add(fact.lower())
            lines.append(f"- {fact} " + "".join(f"[{number}]" for number in cites))
        if lines:
            parts.append(f"### {question}\n" + "\n".join(lines))
    return add_badges("## In detail\n" + "\n\n".join(parts), book) if parts else ""


def assemble(turn, topic, book, questions, notes, wanted):
    groups = merge_facts(notes, book, topic)
    conflicts, missing = find_conflicts(notes, book, topic), unanswered(questions, notes)
    shown = set()
    if turn.limits.tier == "small":
        text = overview(topic, book, questions, notes, shown)
    else:
        text = write_findings(turn, topic, questions, groups)
    text = re.sub(r"\s?\[(\d{1,2})\]", lambda m: m.group(0) if 0 < int(m.group(1)) <= len(book) else "", text)
    text = add_badges(rank_bullets(text, book, 3 * turn.limits.questions), book)
    backed = sum(1 for _cites, _fact, sites in groups if sites >= 2)
    sites = len({site_key(s.url) for s in book.sources})
    short = f"Only {sites} of {wanted} websites could be read. " if sites < wanted else ""
    method = (f"**How this was researched:** {short}{len(questions)} questions (the last one looks for criticism), "
              f"{len(book)} pages from {sites} independent sites, "
              f"{len(groups)} facts, {backed} of them backed by two or more sites. "
              "✔ means independent sites agree, ⚠ means one source only.")
    against = disagreements(conflicts)
    gaps = "## Not found\nNo usable facts for:\n" + "\n".join(f"- {q}" for q in missing) if missing else ""
    detail = details(topic, book, questions, notes, shown)
    parts = [f"# {topic[:1].upper() + topic[1:]}", text, detail, against, gaps,
             source_lines(book), method]
    return "\n\n".join(part for part in parts if part)
