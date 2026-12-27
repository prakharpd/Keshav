"""
Pick the product and the sort order out of what the user typed.
"""


import re


SHOP_BRANDS = {
    "amazon": "Amazon",
    "flipkart": "Flipkart",
    "myntra": "Myntra",
    "zomato": "Zomato",
    "swiggy": "Swiggy",
    "nykaa": "Nykaa",
    "ajio": "Ajio",
    "meesho": "Meesho",
}

_SHOP_FILLER = re.compile(
    r"\b("
    r"find\s+me|find|show\s+me|get\s+me|tell\s+me|tell|give\s+me|search\s+for|look\s+up|"
    r"most\s+expensive|least\s+expensive|less\s+expensive|most\s+affordable|affordable|expensive|"
    r"costliest|priciest|highest\s+priced?|"
    r"what\s+is\s+the|what\s+is|what's\s+the|whats|"
    r"which|where|can\s+you|could\s+you|"
    r"buy|cheapest|cheap|best|lowest\s+price|"
    r"from\s+\w+|on\s+\w+|"
    + "|".join(re.escape(name) for name in SHOP_BRANDS)
    + r"|"
    r"amazon\.in|amazon\.com|"
    r"from|on|in|at|for|of|to|"
    r"the|a|an|me|please"
    r")\b",
    re.IGNORECASE,
)

_LOW_FIRST = re.compile(r"\b(cheapest|cheap|lowest|least\s+expensive|less\s+expensive|most\s+affordable|"
                        r"affordable|low\s+to\s+high|sort\s+by\s+price)\b", re.IGNORECASE)
_HIGH_FIRST = re.compile(r"\b(expensive|costliest|priciest|highest\s+priced?|high\s+to\s+low)\b", re.IGNORECASE)

# names often typed in two words, which shops write as one: "I phone", "Mac Book"
_SPLIT_NAME = re.compile(r"\b(i(?=[\s-]+(?:phone|pad|mac)\b)|mac(?=[\s-]+book\b)|air(?=[\s-]+pods\b)|"
                         r"one(?=[\s-]+plus\b)|play(?=[\s-]+station\b))[\s-]+", re.IGNORECASE)


def product_query(user_text: str) -> str:
    query = _SHOP_FILLER.sub(" ", user_text or "")
    query = _SPLIT_NAME.sub(lambda match: match.group(1).lower(), re.sub(r"\s+", " ", query)).strip(" .,:;!?")
    return (query or (user_text or "laptop").strip())[:80]


def price_order(user_text: str) -> str:
    """"low" for cheapest first, "high" for most expensive first, "" when no order is asked."""
    if _LOW_FIRST.search(user_text or ""):
        return "low"
    return "high" if _HIGH_FIRST.search(user_text or "") else ""
