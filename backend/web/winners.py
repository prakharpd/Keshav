"""
"Who won the last world cup?" Pages list winners of many years, and a small
model picks any of them. Code finds the newest ones and puts them first.
"""

import re

from backend.web.text import clean_ws, tokens

ASKS_WINNER = re.compile(r"\bwho won\b|\b(last|latest|current|recent|reigning)\b.*\b(winners?|champions?)\b|"
                         r"\b(winners?|champions?)\b.*\b(last|latest|current|recent)\b", re.IGNORECASE)
WON = re.compile(r"\b(won|wins|win|beat|beating|defeat(ed|ing)|champions?|winners?|title)\b", re.IGNORECASE)
YEAR = re.compile(r"\b(?:19|20)\d\d\b")
RESULT = re.compile(r"\b(won (the|their|its|his|her|by|\d)|(has|have|was|were) won|crowned|beat|beating|defeat(ed|ing)|"
                    r"(is|are|became|become|becomes) (the|a|\w+) .{0,40}champions?|winners?:)", re.IGNORECASE)
BESIDE_IT = re.compile(r"\b(before|favou?rites?|qualif\w+|friendly|previous(ly)?|entered|defending|hosts?|bid)\b", re.IGNORECASE)
LIST_TITLE = re.compile(r"\b(?:19|20)\d\d\s*(?:-|–|to)\s*(?:19|20)\d\d\b")  # "winners 1975 to 2026" names nobody
LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")  # [text](address): only the text says something
SOURCE = re.compile(r"^\[(\d{1,2})\] ")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
ORDER_WORDS = {"last", "latest", "current", "recent", "reigning", "won", "winner", "win", "champion", "team", "country"}
ASKS_LATEST = re.compile(r"\b(last|latest|most recent|current|reigning)\b", re.IGNORECASE)
ASKS_MORE = re.compile(r"\b(and|how|why|where|score|captain|details?)\b|,", re.IGNORECASE)
SHORT = 12  # words
SHOWN = 4
LONGEST = 260


def with_year(query, question, this_year):
    """"last world cup winner" finds pages about the one before. With the year it finds the newest."""
    if ASKS_WINNER.search(question) and ASKS_LATEST.search(question) and not YEAR.search(question + query):
        return f"{query} {this_year}"
    return query


def says_the_result(line):
    return bool(RESULT.search(line)) and not BESIDE_IT.search(line)


def only_the_winner(question, lines):
    """"Who won the last world cup?" needs the newest results and nothing else. With whole pages
    next to them, even an 8B model picked an older winner."""
    plain = ASKS_LATEST.search(question) and not ASKS_MORE.search(question) and len(question.split()) <= SHORT
    return bool(plain) and any(says_the_result(line) for line in lines.splitlines()[1:2])


def winner_lines(question, pages, this_year):
    """The newest lines of the pages that say who won, with their source numbers. "" when the
    question is not about a winner, or names its own year."""
    if not ASKS_WINNER.search(question) or YEAR.search(question):
        return ""
    subject = set(tokens(question)) - ORDER_WORDS
    source, found, seen = "", [], set()
    for line in pages.splitlines():
        head = SOURCE.match(line)
        source = head.group(1) if head else source
        for sentence in SENTENCE_END.split(line):
            sentence = clean_ws(LINK.sub(r"\1 ", sentence))[:LONGEST]
            years = [int(y) for y in YEAR.findall(sentence) if int(y) <= this_year]
            about = subject and len(subject & set(tokens(sentence))) * 2 >= len(subject)
            if years and about and WON.search(sentence) and sentence not in seen and not head \
                    and not LIST_TITLE.search(sentence):
                seen.add(sentence)
                found.append((says_the_result(sentence), max(years), f"- [{source}] {sentence}"))
    found.sort(key=lambda row: (-row[1], not row[0]))
    if not found:
        return ""
    lines = "\n".join(text for _sure, _year, text in found[:SHOWN])
    return f"Newest results in these pages, newest first (it is {this_year} now):\n{lines}"
