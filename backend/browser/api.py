"""
What the rest of the app calls to use the browser.

Every call is handed to the browser thread (worker.py), so it is safe to
call from any thread.
"""

from backend.browser.current import close_session, forget_session, get_session
from backend.browser.navigate import fetch_html, open_url
from backend.browser.worker import run_in_browser

CRASH_WORDS = ("closed", "crash", "disconnected", "executable")


def short_error(error):
    """Only the first line matters. Playwright's long call log helps nobody."""
    return str(error).splitlines()[0][:200] if str(error) else repr(error)


def browser_run(work):
    """Runs work(session) on the browser thread. A crashed browser is forgotten."""
    try:
        return run_in_browser(lambda: work(get_session()))
    except Exception as error:
        if any(word in short_error(error).lower() for word in CRASH_WORDS):
            forget_session()
        raise


def browser_open(url):
    """Opens a page in the live view. Returns what happened, in words."""
    return browser_run(lambda session: open_url(session, url))


def browser_fetch(url, timeout_ms=15000):
    """Opens a page and returns its HTML. Never raises.

    Gives {"ok", "url", "title", "html", "error"}. The page shows in the live view."""
    try:
        return browser_run(lambda session: fetch_html(session, url, timeout_ms))
    except Exception as error:
        text = short_error(error)
        if "executable doesn't exist" in text.lower():
            text = "Playwright has no browser installed. Run: python -m playwright install chromium"
        return {"ok": False, "url": url, "title": "", "html": "", "error": text}


def browser_close():
    close_session()
