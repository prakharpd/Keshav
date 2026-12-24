"""
Shop results formatting.

The model never writes prices. Listings are read from the store page by
code (see special.py) and formatted here.
"""

from __future__ import annotations

from backend.agent.shop_words import product_query
from backend.agent.browse_targets import shop_search_url, site_name_from_url
from backend.browser.shop_page import parse_shop_listings

_NO_LISTINGS = (
    "I opened the shop search but could not read live prices. Try asking again."
)


def listings_from_text(text: str) -> list[dict]:
    return parse_shop_listings(text or "")


def listings_from_observations(observations: list[tuple[str, str]]) -> list[dict]:
    found: list[dict] = []
    seen: set[str] = set()
    for name, text in observations or []:
        if name not in {"read_page", "list_links"}:
            continue
        for item in parse_shop_listings(text):
            if item["url"] in seen:
                continue
            seen.add(item["url"])
            found.append(item)
    return found


def reply_uses_observed_prices(text: str, listings: list[dict]) -> bool:
    blob = (text or "").replace(",", "").replace(" ", "")
    for item in listings or []:
        digits = "".join(ch for ch in item.get("price", "") if ch.isdigit())
        if digits and digits in blob.replace(",", ""):
            return True
    return False


def _headline_and_specs(title: str) -> tuple[str, str]:
    parts = [piece.strip() for piece in (title or "").split("|") if piece.strip()]
    if not parts:
        return (title or "Listing").strip(), ""
    headline = parts[0]
    specs = []
    for piece in parts[1:]:
        low = piece.lower()
        if "student" in low and "office" in low:
            continue
        if "best " in low or "top " in low:
            continue
        if len(piece) > 48:
            continue
        specs.append(piece)
    return headline[:90], " · ".join(specs[:4])


def _link_label(url: str, store: str = "") -> str:
    site = site_name_from_url(url) or store
    if site:
        return f"View on {site}"
    return "View listing"


def format_shop_reply(listings: list[dict], *, store: str = "") -> str:
    """Human-readable cards with short markdown links (not raw URL dumps)."""
    blocks = []
    for i, item in enumerate(listings, 1):
        headline, specs = _headline_and_specs(item.get("title") or "")
        url = item.get("url") or ""
        price = item.get("price") or ""
        lines = [f"**{i}. {headline}**"]
        if specs:
            lines.append(specs)
        link = f"[{_link_label(url, store)}]({url})" if url else ""
        if price and link:
            lines.append(f"**{price}** · {link}")
        elif price:
            lines.append(f"**{price}**")
        elif link:
            lines.append(link)
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def build_shop_reply(query: str, listings: list[dict], *, store: str = "") -> str:
    rows = [item for item in listings or [] if item]
    if not rows:
        return _NO_LISTINGS
    if not store and rows:
        store = site_name_from_url(rows[0].get("url") or "")
    where = f" on {store}" if store else ""
    header = f"Lowest prices for **{query}**{where}:"
    return header + "\n\n" + format_shop_reply(rows, store=store)
