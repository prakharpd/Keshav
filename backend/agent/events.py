"""The small messages the chat page understands. The loop yields them as it works."""


def thought(text):
    return {"type": "thought", "text": text}


def tool_call(name, args):
    return {"type": "tool_call", "name": name, "args": args}


def tool_result(name, text):
    return {"type": "tool_result", "name": name, "result": (text or "")[:800]}


def token(text):
    """A piece of the answer while it is being written."""
    return {"type": "token", "text": text}


def answer(text):
    """The finished answer. It replaces whatever was streamed."""
    return {"type": "answer", "text": text}


def approval(name, args, reason):
    return {"type": "approval_needed", "name": name, "args": args, "reason": reason}


def needs_you(text, url):
    return {"type": "needs_you", "text": text, "url": url}


def error(text):
    return {"type": "error", "text": text}


def done():
    return {"type": "done"}


def browser_frame():
    """The live browser picture for the page, or None if no page is open."""
    from backend.browser import panel_state

    return panel_state()
