"""
What the live-view panel on the web page calls: its state, and the
person's clicks, scrolling and typing.

Input is queued for the browser thread and answered at once, so the page
never waits on the browser.
"""

from backend.browser import user_input
from backend.browser.address import normalize_ui_url
from backend.browser.current import get_session, peek_session, state
from backend.browser.session import clamp_size
from backend.browser.worker import send_to_browser
from backend.web.blocked import forget_block
from backend.web.text import host_of

# tools whose result the chat page shows in the live view
BROWSER_TOOLS = frozenset(
    {"open_page", "snapshot_page", "click_element", "type_text", "press_enter",
     "download_item", "read_page", "list_links", "close_browser"}
)
INPUT_ACTIONS = {"click", "dblclick", "type", "paste", "key", "back", "forward", "reload"}
NO_PAGE = {"ok": False, "error": "No page is open yet. Type a URL or ask the assistant."}


def panel_state():
    """What the panel needs to know, or None when no browser is open."""
    session = peek_session()
    if session is None or session.page is None:
        return None
    return {
        "type": "browser_frame",
        "ok": True,
        "stream": "/browser/stream",
        "url": session.page.url,
        "viewport": dict(session.viewport),
    }


def browser_frame_event(tool_name=None):
    """The event the chat stream sends after a browser tool, or None for other tools."""
    if tool_name == "close_browser":
        return {"type": "browser_frame", "closed": True}
    if tool_name and tool_name not in BROWSER_TOOLS:
        return None
    return panel_state()


def browser_state():
    return panel_state() or NO_PAGE


def apply_size(size):
    session = peek_session()
    if session is not None:
        session.set_viewport(size["width"], size["height"])


def resize_view(data):
    if data.get("width") is None or data.get("height") is None:
        return {"ok": False, "error": "resize needs width and height."}
    size = clamp_size(data["width"], data["height"])
    state["viewport"] = size  # used when the browser starts
    # Queued, so it runs after a browser that is still starting has finished
    send_to_browser(lambda: apply_size(size))
    return {"ok": True, "viewport": size}


def browser_input(data):
    """One thing the person did in the panel."""
    data = data or {}
    action = str(data.get("action") or "").strip().lower()
    if not action:
        return {"ok": False, "error": "Missing action."}
    if action == "goto":
        url = normalize_ui_url(data.get("url") or "")
        if not url:
            return {"ok": False, "error": "Enter a valid http(s) address."}
        forget_block(host_of(url))
        send_to_browser(lambda: user_input.go_to(get_session(), url))
        return {"ok": True}
    if action == "resize":
        return resize_view(data)
    session = peek_session()
    if session is None:
        return NO_PAGE
    if action == "scroll":
        user_input.add_scroll(data.get("deltaX"), data.get("deltaY"), data.get("x"), data.get("y"))
    elif action in INPUT_ACTIONS:
        forget_block(host_of(session.page.url))  # the person may be ticking a bot check by hand
        send_to_browser(lambda: user_input.run_input(session, action, data))
    else:
        return {"ok": False, "error": f"Unknown action {action!r}."}
    return {"ok": True}
