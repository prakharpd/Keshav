"""Small text tools shared by search, reading and ranking."""

from __future__ import annotations

import re
from urllib.parse import urlparse

STOPWORDS = frozenset(
    """
    a an the and or but if then else of for to in on at by with from as is are was were be been being
    am do does did done have has had having it its this that these those there here i me my we our you
    your he she they them his her their what which who whom whose when where why how can could would
    should will shall may might must not no yes so than too very just also about into over under again
    more most some any each other such own same only up down out off per via tell please give show
    find get want need know let us any many much one
    """.split()
)

_WORD_RE = re.compile(r"[a-z0-9]+")


def host_of(url: str) -> str:
    host = (urlparse(url or "").netloc or "").lower()
    return host[4:] if host.startswith("www.") else host


def stem(word: str) -> str:
    """Very light stemming so 'winners' matches 'winner'."""
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("es"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokens(text: str, *, keep_stopwords: bool = False) -> list[str]:
    words = _WORD_RE.findall((text or "").lower())
    if not keep_stopwords:
        words = [w for w in words if w not in STOPWORDS]
    return [stem(w) for w in words]


def clean_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def clip(text: str, limit: int) -> str:
    text = text or ""
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut + "…"
