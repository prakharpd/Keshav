"""Real prices from a shop's own search page. Code reads them, never the model."""

from backend.browser import browser_open, browser_run
from backend.browser.shop_page import parse_shop_listings, shop_results_text
from backend.tools.base import Result
from backend.tools.words import words
from backend.web.blocked import bot_check_in
from backend.web.shop_reply import build_shop_reply
from backend.web.shop_urls import shop_url
from backend.web.shop_words import SHOP_BRANDS, product_query, wants_price_sort
from backend.web.text import tokens

DEFAULT_STORE = "amazon"
SHOWN = 5
EXTRAS = {"price", "cheap", "cheapest", "buy", "online", "india", "best", "deal", "cost"}
VARIANTS = set(tokens("plus pro max mini ultra lite air fold flip"))
NOT_PRODUCT = words("price|prices|cost|costs|how|much|is|are|does|do|what|about|check|compare|and|then|also|now|today|"
                    "online|india|deal|deals|rs|rupees|" + "|".join(SHOP_BRANDS))


def store_in(*texts):
    for text in texts:
        for name in SHOP_BRANDS:
            if name in text.lower():
                return name
    return DEFAULT_STORE


def matches(item, title):
    """Every word of the product ("iphone", "16") has to be in the title."""
    wanted, found = set(tokens(item)) - EXTRAS, set(tokens(title))
    return wanted <= found and not (found - wanted) & VARIANTS


def closest(item, listings):
    """Listings that share the most words with the product first ("16 Plus" before "17")."""
    wanted = set(tokens(item)) - EXTRAS
    return sorted(listings, key=lambda row: -len(wanted & set(tokens(row["title"]))))


def product_in(text):
    """The product in a sentence, or "" when it names none ("what about flipkart")."""
    left = NOT_PRODUCT.sub(" ", product_query(text)) if text.strip() else ""
    return " ".join(left.split()).strip(" ?.,'")


def shop_price(args, turn):
    store = store_in(turn.message, turn.request)
    before = turn.session.turns[-1]["user"] if turn.session.turns else ""
    item = product_in(args["input"]) or product_in(turn.request) or product_in(before)
    if not item:
        return Result("No product named", ok=False, reply="Which product should I look up?")
    url = shop_url(store, item, wants_price_sort(turn.message))
    if browser_open(url).startswith("Blocked"):
        return Result(f"{store} shows a bot check", ok=False, blocked_url=url)
    title, text = browser_run(lambda session: (session.page.title(), shop_results_text(session.page)))
    if bot_check_in(title, text):
        return Result(f"{store} shows a bot check", ok=False, blocked_url=url)
    listings = parse_shop_listings(text)
    if not listings:
        return Result("No listings", ok=False,
                      reply=f"I opened [{SHOP_BRANDS[store]}]({url}) but could not read prices from it. "
                            "Look at the browser panel; if it asks you to prove you are human, do that and ask again.")
    exact = [row for row in listings if matches(item, row["title"])]
    rows = (exact or closest(item, listings))[:SHOWN]
    reply = build_shop_reply(item, rows, store=SHOP_BRANDS[store])
    if not exact:
        reply = f"No listing matched “{item}” exactly. These came closest.\n\n" + reply
    return Result(f"Read {len(listings)} listings from {store}", reply=reply,
                  listed=[(row["title"], row["url"]) for row in rows])
