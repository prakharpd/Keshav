"""
Open a web page like a person would and get its readable text.

The real browser is tried first (it runs JavaScript, accepts cookies, and
the chat UI shows it live). If the browser is missing or blocked, plain
HTTP is used. Only the main article text is kept, not menus or ads.
"""

import re
from dataclasses import dataclass
from html import unescape

import requests

from backend.web.blocked import BOT_CHECK_ERROR, block_for, block_reason, bot_check_in, remember_block
from backend.web.html_text import MAX_PAGE_CHARS, extract_text
from backend.web.text import clean_ws, host_of

# says honestly what it is, and asks for markdown where a site can give it
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; KeshavAssistant/3.0)",
            "Accept": "text/markdown, text/html;q=0.9, */*;q=0.5"}
_SKIP_EXT = (".zip", ".exe", ".mp4", ".mp3", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".dmg")


@dataclass
class Page:
    url: str
    title: str = ""
    text: str = ""
    ok: bool = False
    error: str = ""
    via: str = ""

    @property
    def host(self) -> str:
        return host_of(self.url)


def _read_with_browser(url: str, timeout_ms: int) -> Page:
    from backend.browser import browser_fetch

    result = browser_fetch(url, timeout_ms=timeout_ms)
    if not result.get("ok"):
        return Page(url, ok=False, error=result.get("error") or "browser failed", via="browser")
    title = result.get("title") or ""
    text = extract_text(result.get("html") or "", result.get("url") or url)
    if bot_check_in(title, text):
        return Page(url, title, "", False, BOT_CHECK_ERROR, "browser")
    if len(text) < 80:
        return Page(url, title, text, False, "The page had no readable text.", "browser")
    return Page(result.get("url") or url, title, text, True, "", "browser")


def _read_with_http(url: str, timeout: int) -> Page:
    try:
        response = requests.get(url, headers=_HEADERS, timeout=timeout)
    except requests.RequestException as exc:
        return Page(url, ok=False, error=exc.__class__.__name__, via="http")
    if not response.ok:
        return Page(url, ok=False, error=f"HTTP {response.status_code}", via="http")
    ctype = (response.headers.get("content-type") or "").lower()
    if "html" not in ctype and "text" not in ctype:
        return Page(url, ok=False, error=f"Not a web page ({ctype or 'unknown type'}).", via="http")
    if not response.encoding or response.encoding.lower() == "iso-8859-1":
        response.encoding = response.apparent_encoding or "utf-8"
    body = response.text
    title_match = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
    title = clean_ws(unescape(title_match.group(1))) if title_match else ""
    text = extract_text(body, url) if "html" in ctype else body[:MAX_PAGE_CHARS]
    if bot_check_in(title, text):
        return Page(url, title, "", False, BOT_CHECK_ERROR, "http")
    if len(text) < 80:
        return Page(url, title, text, False, "The page had no readable text.", "http")
    return Page(url, title, text, True, "", "http")


def read_url(url: str, *, use_browser: bool = True, timeout_s: int = 15) -> Page:
    """Read one page. Never raises: check page.ok."""
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        return Page(url, ok=False, error="Only http and https addresses can be opened.")
    if url.lower().split("?")[0].endswith(_SKIP_EXT):
        return Page(url, ok=False, error="That link is a file, not a web page.")

    reason = block_for(host_of(url))
    if reason:  # we were stopped here a moment ago: do not knock again
        return Page(url, ok=False, error=f"Skipped: the site {reason}, as seen a moment ago.", via="skipped")

    first_error = ""
    if use_browser:
        page = _read_with_browser(url, timeout_s * 1000)
        if page.ok:
            return page
        first_error = page.error
    page = _read_with_http(url, timeout_s)
    if page.ok:
        return page
    if BOT_CHECK_ERROR in (first_error, page.error):
        page.error = BOT_CHECK_ERROR  # the most useful thing to say
    page.error = page.error or first_error
    if not block_reason(page.error) and block_reason(first_error):
        page.error = first_error  # the browser was refused and plain HTTP failed in another way
    reason = block_reason(page.error)
    if reason:
        remember_block(host_of(url), reason)
    return page
