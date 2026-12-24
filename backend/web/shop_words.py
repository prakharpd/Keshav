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
    r"find\s+me|find|show\s+me|get\s+me|search\s+for|look\s+up|"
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

_PRICE_SORT_RE = re.compile(
    r"\b(cheapest|cheap|lowest\s+price|lowest|price\s+low\s+to\s+high|sort\s+by\s+price)\b",
    re.IGNORECASE,
)


def product_query(user_text: str) -> str:
    query = _SHOP_FILLER.sub(" ", user_text or "")
    query = re.sub(r"\s+", " ", query).strip(" .,:;!?")
    return (query or (user_text or "laptop").strip())[:80]


def wants_price_sort(user_text: str) -> bool:
    return bool(_PRICE_SORT_RE.search(user_text or ""))
