"""
Tidies the source numbers in an answer and lists the sources under it.
"""

import re

MOST_SOURCES = 4
NO_WORDS = "I read these pages but could not put an answer together. The links are below."
# a line copied from the source list we gave: "[1] Title (site.com)"
ECHOED = re.compile(r"^\s*\[\d{1,2}\]\s[^\n]*\([\w.-]+\.[a-z]{2,}\)\s*$", re.MULTILINE)
# small models like to end with their own "Source: [1] ..." under the answer
OWN_SOURCES = re.compile(r"(\n\s*\**sources?\**\s*:[\s\S]*|\s*\bsources?\s*:\s*\[\d{1,2}\][^\n]*|"
                         r"\n\s*(\[\d{1,2}\][,;\s]*)+)$", re.IGNORECASE)
# words copied from our own instructions
LEAD_IN = re.compile(r"^\s*(the\s+)?direct answer(\s+is)?\s*:\s*", re.IGNORECASE)


def cleaned(turn, text):
    """The answer without made-up citation numbers and copied lines."""
    text = OWN_SOURCES.sub("", ECHOED.sub("", only_real_numbers(turn, text)).strip())
    return LEAD_IN.sub("", text).strip()


def only_real_numbers(turn, text):
    """Drops citation numbers that point at no source."""
    return re.sub(r"\s?\[(\d{1,2})\]", lambda m: m.group(0) if 0 < int(m.group(1)) <= len(turn.sources) else "", text)


def source_list(turn, text):
    cited = sorted({int(n) for n in re.findall(r"\[(\d{1,2})\]", text) if 0 < int(n) <= len(turn.sources)})
    lines = []
    for number in cited or range(1, min(len(turn.sources), MOST_SOURCES) + 1):
        title, url = turn.sources[number - 1]
        lines.append(f"- [{number}] [{title[:80]}]({url})" if url else f"- [{number}] {title}")
    return "\n\n**Sources**\n" + "\n".join(lines) if lines else ""
