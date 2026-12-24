"""
Cheap gate: should this user message go to the browser, and do they want pictures?

Small models never get a JSON "chat vs browse" vote. Live facts and
"show me" requests must open the web; timeless writing tasks stay in chat.
If we cannot tell, browse — fake news is worse than an extra search.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_NEWS_RE = re.compile(
    r"\b(latest|today|now|current|news|headline|breaking)\b",
    re.IGNORECASE,
)

_BROWSE_RE = re.compile(
    r"\b("
    r"latest|today|now|current|news|headline|price|stock|score|"
    r"weather|forecast|temp\w*|"
    r"search|look\s*up|lookup|visit|website|web\s*site|url|http|"
    r"who\s+won|what\s+happened|breaking|"
    r"amazon|flipkart|myntra|zomato|swiggy|nykaa|ajio|meesho|"
    r"cheapest|cheap|buy"
    r")\b",
    re.IGNORECASE,
)

_MATH_RE = re.compile(
    r"\d+\s*[\+\-*/x×÷=]\s*\d+"
    r"|what(?:'s|\s+is)\s+\d"
    r"|\b(calculate|plus|minus|divided\s+by)\b",
    re.IGNORECASE,
)

_KEYBOARD_ROWS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")

_IMAGE_RE = re.compile(
    r"\b("
    r"show\s+me|picture|pictures|photo|photos|image|images|logo|"
    r"what\s+does\s+it\s+look\s+like|look\s+like"
    r")\b",
    re.IGNORECASE,
)

# Only used when no live-fact / image words are present.
_CHAT_RE = re.compile(
    r"\b("
    r"explain|write|translate|poem|poetry|summarize|summary|"
    r"rewrite|rephrase|draft|joke|story|"
    r"tell\s+me\s+about|describe"
    r")\b",
    re.IGNORECASE,
)

_GREET_RE = re.compile(
    r"^\s*("
    r"hi+|hello|hey|yo|sup|hiya|"
    r"thanks|thank you|thx|"
    r"ok|okay|yes|no|bye|"
    r"good\s*(morning|afternoon|evening|night)|"
    r"how are you|what'?s up"
    r")[.!?]*\s*$",
    re.IGNORECASE,
)

# The agent itself — never a web search. "who is the prime minister" still browses.
_IDENTITY_RE = re.compile(
    r"^\s*("
    r"who\s+are\s+you|"
    r"what\s+are\s+you|"
    r"what'?s\s+your\s+name|"
    r"what\s+is\s+your\s+name|"
    r"what\s+can\s+you\s+do|"
    r"what\s+do\s+you\s+do|"
    r"introduce\s+yourself|"
    r"who\s+am\s+i\s+(talking|speaking)\s+to"
    r")\s*[.!?]*\s*$",
    re.IGNORECASE,
)

# "so who are you?" is still identity — not a Bing query for the word "so".
_LEADING_FILLER_RE = re.compile(
    r"^\s*(so|well|ok|okay|um+|uh+|hey|hi|hello|please|then|and|but|like)\s*[,.]?\s+",
    re.IGNORECASE,
)


def _strip_leading_filler(text: str) -> str:
    message = (text or "").strip()
    while True:
        stripped = _LEADING_FILLER_RE.sub("", message, count=1).strip()
        if stripped == message:
            return message
        message = stripped


@dataclass(frozen=True)
class NeedWeb:
    action: str  # "answer" | "browse"
    needs_images: bool


def is_identity_query(text: str) -> bool:
    message = (text or "").strip()
    if not message:
        return False
    return bool(
        _IDENTITY_RE.match(message)
        or _IDENTITY_RE.match(_strip_leading_filler(message))
    )


def is_news_query(text: str) -> bool:
    return bool(_NEWS_RE.search(text or ""))


def looks_like_mash(text: str) -> bool:
    """Keyboard-row smash or almost no vowels — not a real question."""
    compact = re.sub(r"[^a-z]", "", (text or "").lower())
    if len(compact) < 6:
        return False
    for row in _KEYBOARD_ROWS:
        if row in compact or compact in row:
            return True
    vowels = len(re.findall(r"[aeiou]", compact))
    return vowels / len(compact) < 0.18


def classify_need(text: str) -> NeedWeb:
    """Classify the latest user message. Empty text stays in chat."""
    message = (text or "").strip()
    if not message:
        return NeedWeb(action="answer", needs_images=False)

    needs_images = bool(_IMAGE_RE.search(message))
    if needs_images:
        return NeedWeb(action="browse", needs_images=True)

    if is_identity_query(message):
        return NeedWeb(action="answer", needs_images=False)

    if _BROWSE_RE.search(message):
        return NeedWeb(action="browse", needs_images=False)

    if _MATH_RE.search(message) or looks_like_mash(message):
        return NeedWeb(action="answer", needs_images=False)

    if _GREET_RE.match(message):
        return NeedWeb(action="answer", needs_images=False)

    words = re.findall(r"[A-Za-z']+", message)
    if len(words) <= 2:
        return NeedWeb(action="answer", needs_images=False)

    if _CHAT_RE.search(message):
        return NeedWeb(action="answer", needs_images=False)

    # Unsure: search rather than invent facts.
    return NeedWeb(action="browse", needs_images=False)
