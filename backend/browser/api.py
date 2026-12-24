"""
What the rest of the app calls to use the browser as a tool.

Every call is handed to the browser thread (worker.py), so it is safe to
call from any thread.
"""

from backend.browser import tool_actions
from backend.browser.current import close_session, forget_session, get_session, peek_session
from backend.browser.navigate import fetch_html, open_url
from backend.browser.worker import run_in_browser

NO_PAGE = "Error: no page is open yet. Call action='open' with a url first."
CRASH_WORDS = ("closed", "crash", "disconnected", "executable")


def short_error(error):
    """Only the first line matters to the model. Playwright's long call log wastes its memory."""
    return str(error).splitlines()[0][:200] if str(error) else repr(error)


def do_action(action, url, index, text):
    session = get_session()
    if action == "open":
        return open_url(session, url)
    runners = {
        "snapshot": lambda: tool_actions.take_snapshot(session),
        "click": lambda: tool_actions.click_item(session, int(index)),
        "type": lambda: tool_actions.type_into_item(session, int(index), text),
        "press_enter": lambda: tool_actions.press_enter(session),
        "download": lambda: tool_actions.download_item(session, int(index)),
        "read": lambda: tool_actions.read_page(session),
        "links": lambda: tool_actions.list_links(session),
    }
    if action not in runners:
        return f"Error: unknown action {action!r}"
    return runners[action]()


def browser_action(action, url=None, index=None, text=None):
    """The one entry point for the agent's browser tools. Always returns text."""
    print(f"[browser_action] action={action!r} url={url!r} index={index!r}", flush=True)
    if action == "close":
        close_session()
        return "Browser closed."
    if action != "open" and peek_session() is None:
        return NO_PAGE
    try:
        result = run_in_browser(lambda: do_action(action, url, index, text))
    except Exception as error:
        result = f"Error: {type(error).__name__}: {short_error(error)}"
        if action == "open":
            forget_session()
    print(f"[browser_action] result: {str(result)[:200]}", flush=True)
    return result


def browser_fetch(url, timeout_ms=15000):
    """Opens a page and returns its HTML. Never raises.

    Gives {"ok", "url", "title", "html", "error"}. The page shows in the live view."""
    try:
        return run_in_browser(lambda: fetch_html(get_session(), url, timeout_ms))
    except Exception as error:
        text = short_error(error)
        if "executable doesn't exist" in text.lower():
            text = "Playwright has no browser installed. Run: python -m playwright install chromium"
        if any(word in text.lower() for word in CRASH_WORDS):
            forget_session()
        return {"ok": False, "url": url, "title": "", "html": "", "error": text}


def browser_close():
    close_session()
