"""Which listings answer the question: the product asked for, in the price order asked for."""

import re
from statistics import median

from backend.web.text import tokens

EXTRAS = {"price", "cheap", "cheapest", "buy", "online", "india", "best", "deal", "cost"}
VARIANTS = set(tokens("plus pro max mini ultra lite air fold flip"))
MODEL_NUMBER = re.compile(r"^(?!m\d$)[a-z]?\d+[a-z]?$")  # 16, 16e, s24. Not a chip such as m5
KIND = set(tokens("phone mobile smartphone"))  # phone listings rarely say that they are phones
ADD_ONS = set(tokens("case cover protector guard tempered sleeve pouch sticker skin strap cable adapter charger stand"))
FAR_BELOW = 0.2  # of the middle price: that cheap, with such a word, is an add-on


def wanted_words(item):
    """The words a listing has to show. "samsung phone" only needs "samsung"."""
    words = set(tokens(item)) - EXTRAS
    return words - KIND or words


def matches(item, title):
    """Every word of the product ("iphone", "16") has to be in the title. With a model
    number, "16" is not answered with a "16 Plus". Without one, every kind counts."""
    wanted, found = wanted_words(item), set(tokens(title))
    numbered = any(MODEL_NUMBER.match(word) for word in wanted)
    return wanted <= found and not (numbered and (found - wanted) & VARIANTS)


def closest(item, listings):
    """Listings that share the most words with the product first ("16 Plus" before "17")."""
    wanted = wanted_words(item)
    return sorted(listings, key=lambda row: -len(wanted & set(tokens(row["title"]))))


def price_of(row):
    return float(re.sub(r"[^\d.]", "", row["price"]).strip(".") or 0)


def is_add_on(item, row, middle):
    """A case or charger for the product is not the product."""
    wanted = wanted_words(item)
    if wanted & ADD_ONS or not set(tokens(row["title"])) & ADD_ONS:
        return False
    made_for = any(re.search(rf"\b(for|compatible with)\s+(apple\s+)?{re.escape(word)}\b", row["title"], re.I)
                   for word in wanted)
    return made_for or price_of(row) < FAR_BELOW * middle


def pick_rows(item, listings, order, count):
    """(the rows to show, True when they are the product asked for).
    order is "low", "high" or "" for the shop's own order."""
    if order:  # the shop's own sorting is not trusted
        listings = sorted(listings, key=price_of, reverse=order == "high")
    middle = median(map(price_of, listings)) if listings else 0
    products = [row for row in listings if not is_add_on(item, row, middle)]
    exact = [row for row in products if matches(item, row["title"])]
    near = [row for row in closest(item, products) if wanted_words(item) & set(tokens(row["title"]))]
    return (exact or near)[:count], bool(exact)
