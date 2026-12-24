"""
Real links from a page. Search engines hide the true address inside a
tracking redirect; here we dig it out.
"""

import base64
from urllib.parse import parse_qs, unquote, urlparse, urljoin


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
    # Shops add a long tracking tail after /ref=. Cutting it keeps the link
    # short and makes the same product's different links look the same.
    marker = href.find("/ref=")
    return href[:marker] if marker != -1 else href


def list_links_on_page(page, limit=60):
    """Every visible link on the page with its real address.

    A snapshot shows the words of a link but not where it goes. A model
    without the real address tends to invent one that looks right and fails.
    """
    best_text = {}  # address -> the longest text seen for it
    for element in page.query_selector_all("a"):
        try:
            if not element.is_visible():
                continue
        except Exception:
            continue
        text = (element.inner_text() or "").strip().replace("\n", " ")
        href = element.get_attribute("href")
        href = clean_href(href, page.url) if href and text else None
        if not href:
            continue
        # one product has many links ("See options", "(36.1K)", the title)
        if len(text) > len(best_text.get(href, "")):
            best_text[href] = text
        if len(best_text) >= limit:
            break
    if not best_text:
        return "(no links with real URLs found on this page)"
    lines = [f'[{i}] "{text[:70]}" -> {href}' for i, (href, text) in enumerate(best_text.items())]
    header = "Real URLs from the page. Copy them EXACTLY - do not edit, shorten or guess any part of them.\n"
    return header + "\n".join(lines)
