"""
Step 5: write the report. The model writes the bottom line and the key
findings from the checked notes. Code writes what it can be trusted with:
confidence marks, disagreements, gaps and the source list.
"""

import re

from backend.research.bullets import add_badges, rank_bullets
from backend.web.sources import kind_of, site_key
from backend.web.text import clip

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


def source_lines(text, book):
    cited = sorted({int(n) for n in re.findall(r"\[(\d{1,2})\]", text) if 0 < int(n) <= len(book)})
    lines = []
    for number in cited or range(1, len(book) + 1):
        source = book.sources[number - 1]
        lines.append(f"- [{number}] [{clip(source.title or source.url, 80)}]({source.url}) ({KINDS[kind_of(source.url)]})")
    return "**Sources**\n" + "\n".join(lines)


def assemble(turn, topic, book, questions, groups, conflicts, missing):
    text = write_findings(turn, topic, questions, groups)
    text = re.sub(r"\s?\[(\d{1,2})\]", lambda m: m.group(0) if 0 < int(m.group(1)) <= len(book) else "", text)
    text = add_badges(rank_bullets(text, book, 3 * turn.limits.questions), book)
    backed = sum(1 for _cites, _fact, sites in groups if sites >= 2)
    method = (f"**How this was researched:** {len(questions)} questions (the last one looks for criticism), "
              f"{len(book)} pages from {len({site_key(s.url) for s in book.sources})} independent sites, "
              f"{len(groups)} facts, {backed} of them backed by two or more sites. "
              "✔ means independent sites agree, ⚠ means one source only.")
    against = disagreements(conflicts)
    gaps = "## Not found\nNo usable facts for:\n" + "\n".join(f"- {q}" for q in missing) if missing else ""
    parts = [f"# {topic[:1].upper() + topic[1:]}", text, against, gaps, source_lines(text + against, book), method]
    return "\n\n".join(part for part in parts if part)
