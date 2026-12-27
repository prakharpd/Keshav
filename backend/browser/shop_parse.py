"""
Cleaning up product cards read from a shop page: tidy the price and title,
drop spam and refurbished junk, drop duplicates.
"""

import re
import unicodedata
from urllib.parse import unquote

ASIN = re.compile(r"/(?:dp|gp/product)/([A-Z0-9]{10})", re.I)
JUNK_TITLE = re.compile(
    r"\b(refurbished|refurbish|refab|renewed|primeos|android\s*(\d+\s*)?(tablet|netbook|laptop)"
    r"|e-?book|e-?reader|netbook|mini\s+laptop)\b",
    re.I,
)
PRODUCT_LINK_PARTS = ("/dp/", "/gp/product/", "/p/")


def normalize_price(price):
    raw = " ".join((price or "").split())
    match = re.search(r"[\d,]+(?:\.\d{1,2})?", raw)
    return "₹" + match.group(0) if match else raw


def product_asin(url):
    match = ASIN.search(url or "")
    return match.group(1).upper() if match else ""


def clean_title(title):
    title = " ".join(unicodedata.normalize("NFKC", title or "").split())
    title = re.sub(r"(\s*\|\s*){2,}", " | ", title)
    return re.sub(r"\s*\|\s*$", "", title).strip()


def looks_like_spam(title, url):
    """Marketplace spam: fancy unicode letters in the link, brand names mashed together."""
    if "%f0%9d" in (url or "").lower():
        return True
    text = f"{title}\n{unquote(url or '')}"
    if any(0x1D400 <= ord(char) <= 0x1D7FF for char in text):
        return True
    return bool(re.search(r"[A-Z]{2,}[a-z]+[A-Z]", title or ""))


def is_junk(title, url):
    if JUNK_TITLE.search(title or "") or looks_like_spam(title, url):
        return True
    return not any(part in (url or "").lower() for part in PRODUCT_LINK_PARTS)


def clean_url(url):
    url = (url or "").strip()
    if url.startswith("//"):
        url = "https:" + url
    url = url.split("?", 1)[0]
    marker = url.find("/ref=")  # everything after /ref= is tracking
    return url[:marker] if marker != -1 else url


def normalize_product(row, min_title=12):
    """A clean {title, price, url}, or None if this row is not a real product."""
    if not isinstance(row, dict):
        return None
    title = clean_title(str(row.get("title") or ""))
    price = normalize_price(str(row.get("price") or ""))
    url = clean_url(str(row.get("url") or ""))
    if len(title) < min_title or not re.search(r"\d", price) or not url.startswith("http"):
        return None
    if is_junk(title, url):
        return None
    return {"title": title[:140], "price": price, "url": url}


def remove_duplicates(rows):
    """Same product link, same shop id (ASIN) or same title start counts once."""
    seen, unique = set(), []
    for item in rows:
        keys = {
            "asin:" + product_asin(item["url"]),
            "url:" + item["url"],
            "title:" + re.sub(r"[^a-z0-9]+", "", item["title"].lower())[:40],
        }
        keys -= {"asin:", "title:"}  # empty ones do not count
        if keys & seen:
            continue
        seen |= keys
        unique.append(item)
    return unique
