"""
The single entry point the LLM calls to control a real browser.

This file only knows about the *tool-calling* surface (what actions
exist, dispatching them, error handling). The actual browser driving
lives in browser_session.py.
"""

from backend.tools.browser_session import BrowserSession, set_research_mode  # noqa: F401 (re-exported)

_session = None  # one shared browser session for the whole app


def browser_action(action, url=None, index=None, text=None):
    """
    The single entry point for all browser actions.

    action: one of "open", "snapshot", "click", "type", "press_enter",
            "download", "read", "close"
    url:    required for "open"
    index:  required for "click", "type", and "download"
    text:   required for "type"

    Returns a plain text string describing what happened — this is
    exactly what gets sent back to the LLM so it can decide what to
    do next.
    """
    global _session

    print(f"[browser_action] action={action!r} url={url!r} index={index!r} text={text!r}", flush=True)

    try:
        result = _run_action(action, url, index, text)
    except Exception as e:
        # Print the REAL error to the terminal so a crash inside
        # browser_action doesn't just look like a vague apology.
        import traceback
        print("[browser_action] ERROR:", flush=True)
        traceback.print_exc()
        # Only the first line matters to the model. The full Playwright
        # "Call log: - retrying click action - waiting 500ms..." wall teaches
        # it nothing and eats the context window.
        short = str(e).splitlines()[0][:200] if str(e) else repr(e)
        result = f"Error: {type(e).__name__}: {short}"

        if action == "open":
            try:
                if _session:
                    _session.close()
            except Exception:
                pass
            _session = None

    print(f"[browser_action] result: {str(result)[:200]}", flush=True)
    return result


def _run_action(action, url, index, text):
    global _session

    if action == "open":
        if _session is None:
            _session = BrowserSession(headless=False)
            _session.start()
        return _session.open(url)

    if _session is None:
        return "Error: no page is open yet. Call action='open' with a url first."

    if action == "snapshot":
        return _session.snapshot()
    if action == "click":
        return _session.click(int(index))
    if action == "type":
        return _session.type_text(int(index), text)
    if action == "press_enter":
        return _session.press_enter()
    if action == "download":
        return _session.download(int(index))
    if action == "read":
        return _session.read_text()
    if action == "links":
        return _session.list_links()
    if action == "close":
        _session.close()
        _session = None
        return "Browser closed."

    return f"Error: unknown action {action!r}"


# --- Plain helpers for research mode (no LLM tool-calling involved) ---

def browser_links():
    if _session is None:
        return []
    return _session.get_links()


def browser_read():
    if _session is None:
        return ""
    return _session.read_text()


def browser_close():
    global _session
    if _session:
        _session.close()
        _session = None


# --- Manual test loop (no AI — just you typing commands) --------------
# Run this with `python -m backend.tools.browser_tool` from the project
# root (not `python backend/tools/browser_tool.py` directly) — the -m
# form is what makes the `backend` package importable above.

if __name__ == "__main__":
    import functools
    print = functools.partial(print, flush=True)  # force immediate output on Windows terminals

    print("Manual browser_action tester. Commands:", flush=True)
    print("  open <url>", flush=True)
    print("  snapshot", flush=True)
    print("  click <index>", flush=True)
    print("  type <index> <text>", flush=True)
    print("  press_enter", flush=True)
    print("  download <index>", flush=True)
    print("  read", flush=True)
    print("  close  (also quits)", flush=True)
    print(flush=True)

    while True:
        raw = input("> ").strip()
        if not raw:
            continue

        parts = raw.split(maxsplit=1)
        cmd = parts[0]
        arg = parts[1] if len(parts) > 1 else None

        if cmd == "open":
            print(browser_action("open", url=arg), flush=True)
        elif cmd == "snapshot":
            print(browser_action("snapshot"), flush=True)
        elif cmd == "click":
            print(browser_action("click", index=arg), flush=True)
        elif cmd == "type":
            idx, _, txt = (arg or "").partition(" ")
            print(browser_action("type", index=idx, text=txt), flush=True)
        elif cmd == "press_enter":
            print(browser_action("press_enter"), flush=True)
        elif cmd == "download":
            print(browser_action("download", index=arg), flush=True)
        elif cmd == "read":
            print(browser_action("read"), flush=True)
        elif cmd == "close":
            print(browser_action("close"), flush=True)
            break
        else:
            print(f"Unknown command: {cmd!r}", flush=True)
