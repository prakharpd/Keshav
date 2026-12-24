"""
The person using the live view: clicks, scrolling, typing, back / forward / reload.

These run on the browser thread and do not wait for pages to finish
loading. The live picture shows the result as it happens.
"""

import threading

from backend.browser.current import peek_session
from backend.browser.worker import send_to_browser

MODIFIER_KEYS = {"Shift", "Control", "Alt", "Meta", "CapsLock", "NumLock", "Fn", "Dead", "Process"}

# Fast scrolling sends many tiny wheel events. One browser wheel call takes
# about 25 ms, so we add them up and send them together.
scroll_waiting = {"dx": 0.0, "dy": 0.0, "x": None, "y": None, "queued": False}
scroll_lock = threading.Lock()


def add_scroll(dx, dy, x, y):
    """Called from a web request. Adds to the waiting scroll and queues one wheel call."""
    with scroll_lock:
        scroll_waiting["dx"] += float(dx or 0)
        scroll_waiting["dy"] += float(dy or 0)
        if x is not None and y is not None:
            scroll_waiting["x"], scroll_waiting["y"] = float(x), float(y)
        if scroll_waiting["queued"]:
            return
        scroll_waiting["queued"] = True
    send_to_browser(do_scroll)


def do_scroll():
    session = peek_session()
    with scroll_lock:
        dx, dy = scroll_waiting["dx"], scroll_waiting["dy"]
        x, y = scroll_waiting["x"], scroll_waiting["y"]
        scroll_waiting.update(dx=0.0, dy=0.0, queued=False)
    if session is None:
        return
    if x is not None:
        session.page.mouse.move(x, y)
    session.page.mouse.wheel(dx, dy)


def click(session, x, y, button="left"):
    side = "right" if str(button).lower() in {"right", "2"} else "left"
    session.page.mouse.click(float(x), float(y), button=side)


def press_key(session, key, modifiers=None):
    name = "Space" if key == " " else str(key or "")
    if not name or name in MODIFIER_KEYS:
        return
    held = modifiers or {}
    parts = [label for label, flag in (("Control", held.get("ctrl")), ("Alt", held.get("alt")), ("Meta", held.get("meta"))) if flag]
    if held.get("shift") and len(name) > 1:
        parts.append("Shift")
    session.page.keyboard.press("+".join(parts + [name]))


def go_to(session, url):
    session.page.goto(url, timeout=20000, wait_until="domcontentloaded")


def go_back(session):
    session.page.go_back(timeout=20000, wait_until="domcontentloaded")


def go_forward(session):
    session.page.go_forward(timeout=20000, wait_until="domcontentloaded")


def reload(session):
    session.page.reload(timeout=20000, wait_until="domcontentloaded")


def run_input(session, action, data):
    """Does one thing the person did in the live view."""
    if action == "click":
        click(session, data.get("x") or 0, data.get("y") or 0, data.get("button") or "left")
    elif action == "dblclick":
        session.page.mouse.dblclick(float(data.get("x") or 0), float(data.get("y") or 0))
    elif action == "type":
        session.page.keyboard.type(str(data.get("text") or ""))
    elif action == "paste":
        session.page.keyboard.insert_text(str(data.get("text") or ""))
    elif action == "key":
        press_key(session, data.get("key"), data.get("modifiers"))
    elif action == "back":
        go_back(session)
    elif action == "forward":
        go_forward(session)
    elif action == "reload":
        reload(session)
