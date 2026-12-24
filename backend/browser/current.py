"""
The one shared browser. It starts the first time something needs it.
"""

from backend.agent import config
from backend.browser.session import BrowserSession
from backend.browser.worker import run_in_browser

DEFAULT_VIEWPORT = {"width": 1280, "height": 800}

state = {"session": None, "viewport": dict(DEFAULT_VIEWPORT)}


def get_session():
    """The open browser, started if needed. Call it on the browser thread."""
    if state["session"] is None:
        state["session"] = BrowserSession(config.BROWSER_HEADLESS, state["viewport"])
    return state["session"]


def peek_session():
    """The open browser, or None. Safe to call from any thread."""
    return state["session"]


def close_session():
    run_in_browser(_close)


def _close():
    session, state["session"] = state["session"], None
    if session is not None:
        session.close()


def forget_session():
    """Drops a browser that crashed, without trying to close it nicely."""
    session, state["session"] = state["session"], None
    if session is not None:
        try:
            run_in_browser(session.close)
        except Exception:
            pass
