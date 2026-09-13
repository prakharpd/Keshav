"""
Helpers for reading things off of a page: building the numbered
"snapshot" list of clickable/typeable elements, and cleaning up the
messy hrefs real websites and search engines produce.

Kept separate from browser_session.py because none of this needs a
BrowserSession — it only ever touches a `page` object or a raw href
string, so it's easy to read and test on its own.
"""

from urllib.parse import urlparse, parse_qs, unquote, urljoin
import base64


def build_page_snapshot(page):
    """
    Look at every visible clickable or typeable thing on the page (and
    inside its iframes) and return:
      - snapshot: a list of {"element": ..., "tag": ..., "text": ...},
        in the order shown — this is what "click 5" looks up later.
      - lines: the same list as human/LLM-readable text, one per index.

    Includes <input>/<textarea> so search boxes are usable, shows
    icon-only buttons (no visible text) as "(icon button)" so popup
    close buttons can still be found, and skips invisible/hidden
    elements so the list isn't full of duplicate mobile-menu items.
    """
    # Look in the main page AND inside every iframe on it. Sites like
    # Bing Images open their big preview panel inside an <iframe>, and
    # without this the snapshot looks identical before and after the
    # click - so the model thinks nothing happened and starts guessing.
    elements = []
    for frame in page.frames:
        try:
            elements += frame.query_selector_all("a, button, input, textarea, img")
        except Exception:
            continue  # cross-origin or closed frame - just skip it

    snapshot = []
    lines = []
    for el in elements:
        try:
            if not el.is_visible():
                continue
        except Exception:
            continue

        tag = el.evaluate("el => el.tagName.toLowerCase()")

        if tag == "input":
            input_type = (el.get_attribute("type") or "text").lower()
            if input_type in ("hidden",):
                continue
            text = (
                el.get_attribute("placeholder")
                or el.get_attribute("aria-label")
                or el.get_attribute("value")
                or f"({input_type} input)"
            )
        elif tag == "textarea":
            text = el.get_attribute("placeholder") or "(text area)"
        elif tag == "img":
            src = (
                el.get_attribute("src")
                or el.get_attribute("data-src")
                or el.get_attribute("data-lazy-src")
            )
            if not src:
                continue  # placeholder/spinner image, nothing to download
            text = el.get_attribute("alt") or el.get_attribute("title") or "(image)"
        else:
            text = (el.inner_text() or "").strip().replace("\n", " ")
            if not text:
                text = (
                    el.get_attribute("aria-label")
                    or el.get_attribute("title")
                    or "(icon button)"
                )

        index = len(snapshot)
        snapshot.append({"element": el, "tag": tag, "text": text})
        lines.append(f"[{index}] {tag} \"{text[:80]}\"")

    lines_text = "\n".join(lines) if lines else "(no interactive elements found)"
    return snapshot, lines_text


def clean_href(href, base_url):
    """Turn a raw href into a real absolute URL, or None if it's not usable."""
    if href.startswith("//"):
        href = "https:" + href

    # "/dp/B0..." and "product.html" are relative - join them to the page
    href = urljoin(base_url, href)

    if not href.startswith("http"):
        return None  # mailto:, javascript:, etc.

    # search engines wrap results in tracking redirects - unwrap to the real target
    if "duckduckgo.com/l/" in href:
        query = parse_qs(urlparse(href).query)
        real_url = query.get("uddg")
        if not real_url:
            return None
        href = unquote(real_url[0])
    elif "bing.com/ck/a" in href:
        href = unwrap_bing_redirect(href) or href

    # Shops bolt a huge tracking tail onto every link. Everything from
    # "/ref=" onward is tracking, and cutting it does three good things:
    # the url becomes short enough to read, it stops eating the model's
    # context, and the four different links to the SAME product collapse
    # into one so the list isn't full of duplicates.
    marker = href.find("/ref=")
    if marker != -1:
        href = href[:marker]

    return href


def unwrap_bing_redirect(href):
    """Bing wraps result links in a tracking redirect with the real URL
    base64-encoded in the 'u' query param, prefixed with 'a1'."""
    query = parse_qs(urlparse(href).query)
    u_param = query.get("u")
    if not u_param:
        return None
    encoded = u_param[0]
    if encoded.startswith("a1"):
        encoded = encoded[2:]
    encoded += "=" * (-len(encoded) % 4)  # restore base64 padding
    try:
        return base64.urlsafe_b64decode(encoded).decode("utf-8", errors="ignore")
    except Exception:
        return None


def list_links_on_page(page, limit=60):
    """
    Every visible link on the page WITH its real URL.

    A snapshot shows link text but hides the URL, so the model had no
    way to quote a real link - and a model with no real link tends to
    invent one that looks right and 404s. This is the fix for that.

    Unlike get_links_on_page() (used by research mode) this keeps links
    to the current site and resolves relative ones like "/dp/B0...",
    which is exactly how shop product links are written.
    """
    elements = page.query_selector_all("a")
    seen = {}  # url -> best text seen for it

    for el in elements:
        try:
            if not el.is_visible():
                continue
        except Exception:
            continue

        href = el.get_attribute("href")
        text = (el.inner_text() or "").strip().replace("\n", " ")
        if not href or not text:
            continue

        href = clean_href(href, page.url)
        if not href:
            continue

        # Several links can point at the same product ("See options",
        # "(36.1K)", the title). Keep whichever has the longest text,
        # since that is nearly always the real product name.
        if href in seen:
            if len(text) > len(seen[href]):
                seen[href] = text
            continue

        seen[href] = text
        if len(seen) >= limit:
            break

    lines = ['[%d] "%s" -> %s' % (i, t[:70], u)
             for i, (u, t) in enumerate(seen.items())]

    if not lines:
        return "(no links with real URLs found on this page)"

    header = (
        "Real URLs from the page. Copy them EXACTLY - do not edit, "
        "shorten or guess any part of them.\n"
    )
    return header + "\n".join(lines)


def get_links_on_page(page):
    """Grab visible links with real URLs — used by research mode to find sources."""
    elements = page.query_selector_all("a")
    results = []
    seen = set()
    for el in elements:
        try:
            if not el.is_visible():
                continue
        except Exception:
            continue
        href = el.get_attribute("href")
        text = (el.inner_text() or "").strip().replace("\n", " ")
        if not href or not text:
            continue

        if href.startswith("//"):
            href = "https:" + href

        if "duckduckgo.com/l/" in href:
            query = parse_qs(urlparse(href).query)
            real_url = query.get("uddg")
            if not real_url:
                continue
            href = unquote(real_url[0])

        elif "bing.com/ck/a" in href:
            unwrapped = unwrap_bing_redirect(href)
            if not unwrapped:
                continue
            href = unwrapped

        if not href.startswith("http"):
            continue
        if "duckduckgo.com" in href or "bing.com" in href:
            continue
        if href in seen:
            continue
        seen.add(href)

        results.append({"text": text[:100], "url": href})
    return results
