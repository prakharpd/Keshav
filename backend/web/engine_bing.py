"""
Search engines that read Bing: plain HTTP first, the real browser as a backup.
"""


import base64
from urllib.parse import parse_qs, quote_plus, urlparse

import requests
from lxml import html as lxml_html

from backend.web.hit import Hit, clean_snippet
from backend.web.text import clean_ws


_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

_HEADERS = {"User-Agent": _UA, "Accept-Language": "en-US,en;q=0.9"}

TIMEOUT = 15


def unwrap_bing(href: str) -> str:
    """Bing wraps every result in bing.com/ck/a?...&u=a1<base64 of the real url>."""
    href = (href or "").replace("&amp;", "&")
    if "bing.com/ck/a" not in href:
        return href
    value = parse_qs(urlparse(href).query).get("u", [""])[0]
    if value.startswith("a1"):
        encoded = value[2:]
        encoded += "=" * (-len(encoded) % 4)
        try:
            return base64.urlsafe_b64decode(encoded).decode("utf-8", "replace")
        except Exception:
            return ""
    return ""


def parse_bing(page_html: str) -> list[Hit]:
    try:
        doc = lxml_html.fromstring(page_html)
    except Exception:
        return []
    hits: list[Hit] = []
    for item in doc.xpath('//li[contains(@class,"b_algo")]'):
        link = item.xpath(".//h2/a")
        if not link:
            continue
        url = unwrap_bing(link[0].get("href") or "")
        title = clean_ws(link[0].text_content())
        if not url or not title:
            continue
        snippet_nodes = item.xpath('.//div[contains(@class,"b_caption")]//p') or item.xpath(".//p")
        snippet = clean_snippet(snippet_nodes[0].text_content()) if snippet_nodes else ""
        hits.append(Hit(title, url, snippet, "bing"))
    return hits


def from_bing(query: str) -> list[Hit]:
    response = requests.get(
        "https://www.bing.com/search",
        params={"q": query, "setlang": "en-US"},
        headers=_HEADERS,
        timeout=TIMEOUT,
    )
    if not response.ok:
        return []
    return parse_bing(response.text)


def from_browser_bing(query: str) -> list[Hit]:
    """Last resort: let the real browser load Bing (passes checks plain HTTP does not)."""
    from backend.browser import browser_fetch

    page = browser_fetch("https://www.bing.com/search?q=" + quote_plus(query), timeout_ms=15000)
    if not page.get("ok"):
        return []
    hits = parse_bing(page.get("html") or "")
    for hit in hits:
        hit.engine = "bing-browser"
    return hits
