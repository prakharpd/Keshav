"""One browser tool call, shown to the chat page as events."""

from backend.agent.common import browser_frame, tool_call, tool_result
from backend.mcp.mcp_server import dispatch


def use_browser(name, args=None):
    """Runs one browser tool. Yields its events and returns the text it gave back."""
    args = args or {}
    yield tool_call(name, args)
    result = dispatch(name, args, approved=True)
    yield tool_result(name, result)
    frame = browser_frame()
    if frame:
        yield frame
    return result
