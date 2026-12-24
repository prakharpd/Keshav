"""Turning what is typed in the address bar into a safe address."""

from urllib.parse import quote_plus, urlparse

BLOCKED_STARTS = ("javascript:", "data:", "file:", "vbscript:")


def normalize_ui_url(raw):
    """Gives an https address, or a search address for plain words. None if it is not allowed."""
    text = (raw or "").strip()
    lowered = text.lower()
    if not text or lowered.startswith(BLOCKED_STARTS):
        return None
    if lowered == "about:blank":
        return text
    looks_like_address = "." in text or "://" in text or lowered.startswith("localhost")
    if not looks_like_address:
        return "https://www.bing.com/search?q=" + quote_plus(text)
    if "://" not in text:
        text = "https://" + text
    parsed = urlparse(text)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return text
