"""
Throwing away page text nobody wants: menus, ads, "3 hrs ago", result counts.
"""

import re

NAV_LINES = frozenset(
    """skip to content|register|sign in|sign out|log in|home|news|sport|business
    |technology|health|culture|arts|travel|earth|audio|video|live|us & canada|uk
    |africa|asia|australia|europe|latin america|middle east|in pictures|menu
    |search|search bbc|subscribe|watch live|more|more from bbc|accessibility help
    |bbc account|cookies|privacy policy|terms of use|contact bbc|work for bbc
    |bbc.com|bbc.co.uk""".replace("\n", "").split("|")
)
SEARCH_PAGE_CHROME = (
    "earn points with every search", "don't have an account", "dont have an account",
    "ai modeallweb", "allwebimages", "microsoft rewards", "sign in to bing",
    "imagesvideosmapsnews", "accessibility feedback", "ai overview", "add it now",
    "discover the world like never before", "microsoft advertising",
    "people also ask", "including results for", "see results for",
    "shop these results", "why this ad", "best match for your search",
)
TIMESTAMP = re.compile(r"^\d+\s*(hr|hrs|min|mins|hour|hours|minute|minutes|day|days)\s+ago$", re.I)
AD_LINE = re.compile(r"(^|\b)(sponsored|promoted|advertisement|advertising)\b|^(ad|ads)\s*·|·\s*(ad|ads|sponsored)\b", re.I)
RESULT_COUNT = re.compile(r"^[\d,]+\s+results$", re.I)
JUST_A_DOMAIN = re.compile(r"^[a-z0-9.-]+\.(com|org|net|in|co\.[a-z]{2}|io|ai)$", re.I)
CHINESE = re.compile(r"[\u4e00-\u9fff]")
OFF_TOPIC_SITES = re.compile(r"zhihu\.com|baidu\.com|weibo\.com|bilibili\.com", re.I)


def is_junk(line):
    key = (line or "").strip().lower()
    if not key or key in NAV_LINES or key in {"sponsored", "ad", "ads", "see more", "promoted"}:
        return True
    if TIMESTAMP.match(key) or AD_LINE.search(key) or RESULT_COUNT.match(key):
        return True
    if JUST_A_DOMAIN.match(key) or OFF_TOPIC_SITES.search(key):
        return True
    if any(snippet in key for snippet in SEARCH_PAGE_CHROME):
        return True
    letters = re.findall(r"[A-Za-z\u4e00-\u9fff]", key)
    return bool(letters) and len(CHINESE.findall(key)) / len(letters) > 0.4


def clean_visible_text(text, limit=3000):
    """Drops menu lines and junk, so the first characters are real page content."""
    kept = []
    for raw in (text or "").splitlines():
        line = " ".join(raw.split())
        if len(line) >= 8 and not is_junk(line):
            kept.append(line)
    return "\n".join(kept)[:limit]
