"""
Opening pages for the agent: a small pause between visits to the same site,
waiting for the page to be usable, and noticing "are you a robot?" walls.
"""

import time
from urllib.parse import urlparse

from backend.browser.page_text import query_from_url

COOLDOWN_SECONDS = 2  # pause between visits to the same site
NO_COOLDOWN = ("duckduckgo", "bing")  # search engines do not mind
OPEN_TIMEOUT_MS = 20000
SETTLE_TIMEOUT_MS = 8000
BOT_WALL_TITLES = ("checking your browser", "just a moment")


def site_of(url):
    host = urlparse(url).netloc.lower()
    return (host[4:] if host.startswith("www.") else host) or "unknown"


def wait_politely(session, url):
    site = site_of(url)
    last = session.last_visit.get(site)
    if last is not None and not any(name in site for name in NO_COOLDOWN):
        pause = COOLDOWN_SECONDS - (time.time() - last)
        if pause > 0:
            session.wait(int(pause * 1000))
    session.last_visit[site] = time.time()


def settle(page):
    """Waits for the page to be readable, but never hangs.

    "networkidle" can wait forever on shop sites that keep sending ads and
    trackers, so we only wait for the page structure."""
    try:
        page.wait_for_load_state("domcontentloaded", timeout=SETTLE_TIMEOUT_MS)
    except Exception:
        pass  # the page is probably usable anyway


def open_url(session, url):
    wait_politely(session, url)
    for attempt in range(2):
        try:
            # Not "load": that waits for every image and ad, and on some
            # sites it never finishes.
            session.page.goto(url, timeout=OPEN_TIMEOUT_MS, wait_until="domcontentloaded")
            settle(session.page)
            session.seek_query = query_from_url(url) or session.seek_query
            title = session.page.title()
            if any(word in title.lower() for word in BOT_WALL_TITLES):
                return f"Blocked: {url!r} showed a bot check page ({title!r}). Try a different source."
            return f"Opened {url!r}. Page title: {title!r}"
        except Exception:
            if attempt == 1:
                raise
            session.wait(1000)


def fetch_html(session, url, timeout_ms=15000):
    """Opens a page and returns its HTML. Used for reading, not clicking."""
    wait_politely(session, url)
    page, timed_out = session.page, False
    try:
        page.goto(url, timeout=timeout_ms, wait_until="domcontentloaded")
    except Exception as error:
        if "timeout" not in str(error).lower():
            raise
        timed_out = True  # a slow site. What loaded so far may be enough
    settle(page)
    session.wait(300)  # let late scripts fill the page
    session.seek_query = query_from_url(url) or session.seek_query
    return {"ok": True, "partial": timed_out, "url": page.url, "title": page.title(), "html": page.content()}
