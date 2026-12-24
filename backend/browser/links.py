"""
Real links from a page. Search engines hide the true address inside a
tracking redirect; here we dig it out.
"""

import base64
from urllib.parse import parse_qs, unquote, urljoin, urlparse


def unwrap_bing_redirect(href):
    """Bing hides the real address, base64 encoded, in the 'u' part of the link."""
    values = parse_qs(urlparse(href).query).get("u")
    if not values:
        return None
    encoded = values[0]
    if encoded.startswith("a1"):
        encoded = encoded[2:]
    encoded += "=" * (-len(encoded) % 4)  # put back the missing padding
    try:
        return base64.urlsafe_b64decode(encoded).decode("utf-8", errors="ignore")
    except Exception:
        return None


def clean_href(href, base_url):
    """A raw link turned into a full address, or None if it is not usable."""
    if href.startswith("//"):
        href = "https:" + href
    href = urljoin(base_url, href)  # "/dp/B0..." becomes a full address
    if not href.startswith("http"):
        return None  # mailto:, javascript:, and so on
    if "duckduckgo.com/l/" in href:
        real = parse_qs(urlparse(href).query).get("uddg")
        if not real:
            return None
        href = unquote(real[0])
    elif "bing.com/ck/a" in href:
        href = unwrap_bing_redirect(href) or href
    # Shops add a long tracking tail after /ref=. Cutting it keeps the link short.
    marker = href.find("/ref=")
    return href[:marker] if marker != -1 else href


def page_links(page, limit=120):
    """(text, address) for every visible link, in page order."""
    best_text = {}  # address -> the longest text seen for it
    for element in page.query_selector_all("a"):
        try:
            if not element.is_visible():
                continue
            text = " ".join((element.inner_text() or "").split())
            href = element.get_attribute("href")
        except Exception:
            continue
        href = clean_href(href, page.url) if href and text else None
        if href and len(text) > len(best_text.get(href, "")):
            best_text[href] = text
        if len(best_text) >= limit:
            break
    return [(text, href) for href, text in best_text.items()]
