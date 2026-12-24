"""
Turn the HTML of a page into its readable text.

Only the main article is kept, not menus or ads. A few price lines are
kept too, because article extractors throw price tags away.
"""

import re

from lxml import html as lxml_html

from backend.web.text import clean_ws

MAX_PAGE_CHARS = 60000
MIN_USEFUL_CHARS = 200


TIME_TAG = re.compile(r"<time\b([^>]*)>(.*?)</time>", re.IGNORECASE | re.DOTALL)
DATETIME_ATTRIBUTE = re.compile(r'datetime="([^"]+)"', re.IGNORECASE)


def keep_time_text(page_html):
    """The article extractor throws <time> tags away, and the dates with them
    ("released on and added on ."). Turn each one into plain text first."""

    def plain(match):
        shown = re.sub(r"<[^>]+>", "", match.group(2)).strip()
        attribute = DATETIME_ATTRIBUTE.search(match.group(1))
        if attribute and not re.search(r"\d{4}", shown):
            return f"{shown} ({attribute.group(1)})".strip()  # "3 days ago (2026-12-20)"
        return shown

    return TIME_TAG.sub(plain, page_html)


def extract_text(page_html: str, url: str = "") -> str:
    """Main readable text of an HTML page."""
    page_html = keep_time_text(page_html)
    text = ""
    try:
        import trafilatura

        text = trafilatura.extract(
            page_html,
            url=url or None,
            include_tables=True,
            include_comments=False,
            favor_recall=True,
        ) or ""
    except Exception:
        text = ""
    plain = _fallback_text(page_html)
    if len(text) < MIN_USEFUL_CHARS:
        text = plain or text
    else:
        text = text + _missing_price_lines(plain, text)
    return tidy(text)[:MAX_PAGE_CHARS]

_PRICE = re.compile(r"(?:₹|Rs\.?|INR|\$|€|£)\s?\d[\d,]*(?:\.\d+)?", re.IGNORECASE)


def _missing_price_lines(plain: str, main: str, limit: int = 8) -> str:
    """The article extractor often drops price tags as 'boilerplate'. Keep a few price lines."""
    found: list[str] = []
    for line in (plain or "").splitlines():
        line = clean_ws(line)
        if 3 < len(line) < 200 and _PRICE.search(line) and line not in main and line not in found:
            found.append(line)
        if len(found) >= limit:
            break
    return ("\nPrices on the page:\n" + "\n".join(found)) if found else ""

_FOOTNOTE = re.compile(r"\[(?:\d{1,3}|[a-z]|citation needed|note \d+|nb \d+)\]", re.IGNORECASE)


def tidy(text: str) -> str:
    """Remove footnote marks like [12] (they would clash with our own [1] source numbers)
    and reference-list lines."""
    text = _FOOTNOTE.sub("", text or "")
    lines = [line for line in text.splitlines() if not line.lstrip().startswith(("↑", "^ "))]
    text = "\n".join(lines)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _fallback_text(page_html: str) -> str:
    try:
        doc = lxml_html.fromstring(page_html)
    except Exception:
        return ""
    for bad in doc.xpath("//script|//style|//nav|//footer|//header|//aside|//form|//noscript|//svg"):
        bad.getparent().remove(bad)
    main = doc.xpath("//main|//article") or [doc]
    lines = [clean_ws(line) for line in main[0].text_content().splitlines()]
    return "\n".join(line for line in lines if len(line) > 3)
