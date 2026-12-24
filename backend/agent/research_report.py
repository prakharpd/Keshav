"""
Step 5 of research: write the report.

The model writes two parts from the checked notes: the bottom line and the
key findings. Code writes the rest, because code can be trusted with it:
the confidence marks, the disagreements, what was not found, the sources.
"""

import re

from backend.agent.grounded import clean_citations
from backend.agent.research_bullets import add_badges, rank_bullets
from backend.web.sources import kind_of, site_key
from backend.web.text import clip

REPORT_PROMPT = """\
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


def note_lines(groups):
    return "\n".join("".join(f"[{n}]" for n in cites) + " " + fact for cites, fact, _sites in groups)


def write_findings(turn, topic, questions, groups):
    notes = clip(note_lines(groups), max(turn.profile.evidence_chars, 5000))
    prompt = REPORT_PROMPT.format(
        topic=topic, today=turn.today, notes=notes, questions="\n".join(f"- {q}" for q in questions)
    )
    try:
        text = turn.llm.chat([{"role": "user", "content": prompt}], temperature=0.2, max_tokens=turn.profile.answer_tokens * 3)
    except Exception as exc:
        text = f"The model failed while writing ({exc}). These are the facts found:\n\n" + "\n".join(f"- {line}" for line in note_lines(groups).splitlines())
    return text.strip()


def conflict_section(conflicts):
    if not conflicts:
        return "## Where sources disagree\nNo conflict found between the pages that were read."
    lines = [f"- [{a.source}] says: {clip(a.fact, 160)}\n  [{b.source}] says: {clip(b.fact, 160)}" for a, b in conflicts]
    return "## Where sources disagree\n" + "\n".join(lines)


def missing_section(missing):
    if not missing:
        return ""
    return "## Not found\nNo usable facts were found for:\n" + "\n".join(f"- {q}" for q in missing)


KIND_NAMES = {"official": "official or academic", "reference": "reference", "news": "news", "web": "general web", "weak": "low reliability"}


SUMMARY_ONLY = 700  # a source with less text than this was a search summary, not a page we could read


def is_summary(source):
    return len(source.text) < SUMMARY_ONLY


def sources_section(report, book):
    cited = sorted({int(n) for n in re.findall(r"\[(\d{1,2})\]", report) if 1 <= int(n) <= len(book)})
    lines = []
    for n in cited or range(1, len(book) + 1):
        source = book.sources[n - 1]
        label = KIND_NAMES[kind_of(source.url)] + (", search summary only" if is_summary(source) else "")
        lines.append(f"- [{n}] [{clip(source.title or source.url, 80)}]({source.url}) ({label})")
    return "**Sources**\n" + "\n".join(lines)


def assemble(topic, text, book, questions, groups, conflicts, missing, max_bullets=10):
    text = clean_citations(text, len(book))
    text = add_badges(rank_bullets(text, book, max_bullets), book)
    confirmed = sum(1 for _c, _f, sites in groups if sites >= 2)
    sites = {site_key(s.url) for s in book.sources}
    summaries = sum(1 for s in book.sources if is_summary(s))
    method = (
        f"**How this was researched:** {len(questions)} questions (the last one looks for criticism), "
        f"{len(book) - summaries} pages read and {summaries} search summaries, from {len(sites)} independent sites, "
        f"{len(groups)} facts, {confirmed} of them "
        f"backed by two or more sites. ✔ means independent sites agree, ⚠ means one source only."
    )
    disagreement = conflict_section(conflicts)
    parts = [f"# {topic[:1].upper() + topic[1:]}", text, disagreement, missing_section(missing), sources_section(text + disagreement, book), method]
    return "\n\n".join(part for part in parts if part)
