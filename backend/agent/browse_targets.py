"""Canonical URLs for browse turns — the model must not invent them."""


from urllib.parse import quote_plus, urlparse

from backend.agent.shop_words import SHOP_BRANDS, product_query, wants_price_sort


def site_name_from_url(url: str) -> str:
    """Amazon.in → Amazon, zomato.com → Zomato, unknown.host → Host."""
    host = urlparse(url or "").netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    if not host:
        return ""
    label = host.split(".")[0]
    if label in SHOP_BRANDS:
        return SHOP_BRANDS[label]
    return label.replace("-", " ").title()


def _named_store_in_text(text: str) -> str | None:
    lowered = (text or "").lower()
    for name in SHOP_BRANDS:
        if name in lowered:
            return name
    return None


def shop_url(store: str, query: str, cheap: bool = False) -> str | None:
    """Search address for a named shop. `store` is a lowercase brand like 'flipkart'."""
    store = (store or "").lower().strip()
    store = next((name for name in SHOP_BRANDS if name in store), "")
    if not store or not query:
        return None
    encoded = quote_plus(query)
    if store == "flipkart":
        return "https://www.flipkart.com/search?q=" + encoded + ("&sort=price_asc" if cheap else "")
    if store == "amazon":
        return "https://www.amazon.in/s?k=" + encoded + ("&s=price-asc-rank" if cheap else "")
    if store == "myntra":
        return "https://www.myntra.com/" + encoded.replace("+", "-")
    if store == "zomato":
        return "https://www.zomato.com/search?q=" + encoded
    if store == "swiggy":
        return "https://www.swiggy.com/search?query=" + encoded
    if store == "nykaa":
        return "https://www.nykaa.com/search/result/?q=" + encoded
    if store == "ajio":
        return "https://www.ajio.com/search/?text=" + encoded
    if store == "meesho":
        return "https://www.meesho.com/search?q=" + encoded
    return None


def shop_search_url(user_text: str) -> str | None:
    store = _named_store_in_text(user_text)
    if not store:
        return None
    return shop_url(store, product_query(user_text), wants_price_sort(user_text))


def is_shop_search_url(url: str) -> bool:
    host = urlparse(url or "").netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    brand = host.split(".")[0]
    if brand not in SHOP_BRANDS:
        return False
    low = (url or "").lower()
    return "/s?" in low or "/search" in low or "/s/" in low or brand in {"myntra", "ajio", "meesho"}


def bing_search_url(user_text: str) -> str:
    return "https://www.bing.com/search?q=" + quote_plus((user_text or "news")[:80])


def search_failed(result: str) -> bool:
    low = (result or "").lower()
    return (
        "no parseable" in low
        or "search failed" in low
        or "search returned no" in low
        or low.startswith("error")
    )
