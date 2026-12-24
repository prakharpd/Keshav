"""
Cut a page into passages (short pieces) that can be scored one by one.
"""


import re
from dataclasses import dataclass

from backend.web.text import clean_ws


_BOILERPLATE = re.compile(
    r"\b(cookie|cookies|subscribe|newsletter|sign up|log in|sign in|privacy policy|terms of use|"
    r"all rights reserved|advertisement|follow us|share this|skip to|read more|click here)\b",
    re.IGNORECASE,
)


@dataclass
class Passage:
    source: int  # 1-based source number
    index: int  # position inside that source
    text: str
    score: float = 0.0


def split_passages(text: str, max_chars: int = 650) -> list[str]:
    """Cut text into passages of roughly max_chars, on line and sentence edges."""
    passages: list[str] = []
    buffer = ""
    for block in re.split(r"\n+", text or ""):
        block = clean_ws(block)
        if len(block) < 25:
            continue
        if _BOILERPLATE.search(block) and len(block) < 140:
            continue
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])", block) if len(block) > max_chars else [block]
        for sentence in sentences:
            if buffer and len(buffer) + len(sentence) + 1 > max_chars:
                passages.append(buffer)
                buffer = ""
            buffer = f"{buffer} {sentence}".strip()
            if len(buffer) >= max_chars * 0.8:
                passages.append(buffer)
                buffer = ""
    if buffer:
        passages.append(buffer)
    return passages
