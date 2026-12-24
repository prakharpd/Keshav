"""
Reading real prices off a shop search page (Amazon, Flipkart), and turning
them into the plain text the shopping flow understands.
"""

import re

from backend.browser.js_files import load_js
from backend.browser.shop_parse import normalize_product, remove_duplicates

SHOP_CARDS_JS = load_js("shop_cards.js")
CARD_SELECTOR = '[data-component-type="s-search-result"], [data-id], a[href*="/dp/"], a[href*="/p/"]'
LISTING_LINE = re.compile(
    r"^\s*\d+\.\s+(.+?)\s+\|\s+(₹\s*[\d,]+(?:\.\d+)?|Rs\.?\s*[\d,]+(?:\.\d+)?)\s+\|\s+(https?://\S+)",
    re.M | re.I,
)


def format_shop_listings(products):
    """One numbered line per product: "1. title | price | link"."""
    rows = remove_duplicates([p for p in (normalize_product(p) for p in products or []) if p])
    if not rows:
        return ""
    lines = [f"PRODUCTS ({len(rows)}):"]
    lines += [f"{i}. {r['title']} | {r['price']} | {r['url']}" for i, r in enumerate(rows, 1)]
    return "\n".join(lines)


def parse_shop_listings(text):
    """The reverse of format_shop_listings: text lines back into products."""
    found, seen = [], set()
    for match in LISTING_LINE.finditer(text or ""):
        item = normalize_product({"title": match.group(1), "price": match.group(2), "url": match.group(3)})
        if item and item["url"] not in seen:
            seen.add(item["url"])
            found.append(item)
    return found


def extract_shop_products(page, limit=8):
    """Reads title, price and link off the product cards of the page."""
    try:
        rows = page.evaluate(SHOP_CARDS_JS) or []
    except Exception:
        rows = []
    products = [item for item in (normalize_product(row) for row in rows) if item]
    return remove_duplicates(products)[:limit]


def shop_results_text(page):
    """The product list as text, or "" if this is not a shop search page."""
    from backend.agent.browse_targets import is_shop_search_url

    if not is_shop_search_url(getattr(page, "url", "") or ""):
        return ""
    try:
        page.wait_for_selector(CARD_SELECTOR, timeout=8000)
    except Exception:
        pass
    listings = format_shop_listings(extract_shop_products(page))
    if listings:
        return listings
    try:
        page.mouse.wheel(0, 1200)  # lazy pages show cards only after a scroll
        page.wait_for_timeout(400)
    except Exception:
        pass
    return format_shop_listings(extract_shop_products(page))
