"""Real prices from a shop's own search page. Code reads them, never the model."""

from backend.browser import browser_open, browser_run
from backend.browser.shop_page import parse_shop_listings, shop_results_text
from backend.tools.base import Result
from backend.tools.words import words
from backend.web.blocked import bot_check_in
from backend.web.shop_pick import pick_rows
from backend.web.shop_reply import build_shop_reply
from backend.web.shop_urls import shop_url
from backend.web.shop_words import SHOP_BRANDS, price_order, product_query

DEFAULT_STORE = "amazon"
SHOWN = 5
NOT_PRODUCT = words("price|prices|cost|costs|how|much|is|are|does|do|what|about|check|compare|and|then|also|now|today|"
                    "online|india|deal|deals|rs|rupees|" + "|".join(SHOP_BRANDS))


def store_in(*texts):
    for text in texts:
        for name in SHOP_BRANDS:
            if name in text.lower():
                return name
    return DEFAULT_STORE


def product_in(text):
    """The product in a sentence, or "" when it names none ("what about flipkart")."""
    left = NOT_PRODUCT.sub(" ", product_query(text)) if text.strip() else ""
    return " ".join(left.split()).strip(" ?.,'")


def read_listings(url):
    """(the products on one search page, True when the shop shows a bot check)."""
    if browser_open(url).startswith("Blocked"):
        return [], True
    title, text = browser_run(lambda session: (session.page.title(), shop_results_text(session.page)))
    if bot_check_in(title, text):
        return [], True
    return parse_shop_listings(text), False


def shop_price(args, turn):
    store = store_in(turn.message, turn.request)
    before = turn.session.turns[-1]["user"] if turn.session.turns else ""
    item = product_in(args["input"]) or product_in(turn.request) or product_in(before)
    if not item:
        return Result("No product named", ok=False, reply="Which product should I look up?")
    order = price_order(turn.message)
    url = shop_url(store, item, order)
    listings, checked = read_listings(url)
    unsorted = bool(order) and not listings and not checked  # some shops show nothing when asked to sort
    if unsorted:
        url = shop_url(store, item)
        listings, checked = read_listings(url)
    if checked:
        return Result(f"{store} shows a bot check", ok=False, blocked_url=url)
    if not listings:
        return Result("No listings", ok=False, try_elsewhere=SHOP_BRANDS[store],
                      reply=f"I opened [{SHOP_BRANDS[store]}]({url}) but could not read prices from it. "
                            "Look at the browser panel; if it asks you to prove you are human, do that and ask again.")
    rows, exact = pick_rows(item, listings, order, SHOWN)
    if not rows:
        return Result("Nothing like it", ok=False, try_elsewhere=SHOP_BRANDS[store],
                      reply=f"[{SHOP_BRANDS[store]}]({url}) showed {len(listings)} results, "
                            f"but none of them is “{item}”.")
    reply = build_shop_reply(item, rows, store=SHOP_BRANDS[store], order=order)
    if not exact:
        reply = f"No listing matched “{item}” exactly. These came closest.\n\n" + reply
    if unsorted:
        reply += (f"\n\n{SHOP_BRANDS[store]} would not sort by price here, so this order covers only "
                  f"the {len(listings)} results it showed first.")
    return Result(f"Read {len(listings)} listings from {store}", reply=reply,
                  listed=[(row["title"], row["url"]) for row in rows])
