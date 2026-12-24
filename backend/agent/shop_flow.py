"""
The shopping flow.

Opens the store's own search page and reads the real prices off it.
The model only chose the store and the product.
"""

from backend.agent.shop_words import product_query, wants_price_sort
from backend.agent.browse_targets import shop_url, site_name_from_url
from backend.agent.browser_step import use_browser
from backend.agent.common import answer, done, thought
from backend.agent.shop_reply import build_shop_reply, listings_from_text


def run_shop(turn, store, product):
    """Yields events. Returns False when the store is not known,
    so the caller can fall back to a web search."""
    cheap = wants_price_sort(turn.message) or wants_price_sort(product)
    product = product_query(product) or product
    url = shop_url(store, product, cheap)
    if not url:
        return False
    name = site_name_from_url(url)
    yield thought(f"Opening {name} and searching for {product}.")
    opened = yield from use_browser("open_page", {"url": url})
    if opened.startswith(("Error", "Blocked")):
        yield answer(f"I could not open {name} ({opened[:120]}).")
        yield done()
        return True
    page_text = yield from use_browser("read_page")
    listings = listings_from_text(page_text)
    yield answer(build_shop_reply(product, listings, store=name))
    yield done()
    return True
