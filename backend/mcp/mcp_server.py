"""
The tool router.

The model never gets a Python handle. It writes a tool name and JSON
arguments; this module looks the name up and runs the matching function.
"""

import inspect
from collections import namedtuple

from backend.mcp.guard import needs_approval
from backend.mcp.tools import browser, filesystem, screen, shell, web

Tool = namedtuple("Tool", "name description example_args run")

TOOLS = {tool.name: tool for tool in [
    Tool("ls_list", "List files in a workspace folder", '{"path": "."}', filesystem.ls_list),
    Tool("ls_read", "Read a workspace file", '{"path": "notes.md"}', filesystem.ls_read),
    Tool("ls_write", "Write a workspace file (creates parent folders)", '{"path": "notes.md", "content": "..."}', filesystem.ls_write),
    Tool("ls_edit_patch", "Replace one unique string in a workspace file", '{"path": "notes.md", "old_string": "a", "new_string": "b"}', filesystem.ls_edit_patch),
    Tool("execute_bash", "Run a shell command in the workspace (30s timeout)", '{"command": "dir"}', shell.execute_bash),
    Tool("run_terminal_command", "Alias of execute_bash", '{"command": "dir"}', shell.run_terminal_command),
    Tool("web_search", "Search the web and return titles + URLs", '{"query": "latest bbc news"}', web.web_search),
    Tool("fetch_url", "Fetch a URL and return readable text", '{"url": "https://..."}', web.fetch_url),
    Tool("read_active_window", "Title of the foreground OS window", "{}", screen.read_active_window),
    Tool("take_screenshot", "Save a desktop screenshot; the text model cannot see pixels", "{}", screen.take_screenshot),
    Tool("open_page", "Open a URL in the real browser", '{"url": "https://..."}', browser.open_page),
    Tool("snapshot_page", "List clickable/typeable elements on the open page", "{}", browser.snapshot_page),
    Tool("click_element", "Click snapshot index", '{"index": 3}', browser.click_element),
    Tool("type_text", "Type into snapshot index", '{"index": 1, "text": "query"}', browser.type_text),
    Tool("press_enter", "Press Enter on the focused control", "{}", browser.press_enter),
    Tool("download_item", "Download snapshot index", '{"index": 5}', browser.download_item),
    Tool("read_page", "Read visible text of the open page", "{}", browser.read_page),
    Tool("list_links", "List real URLs on the open page", "{}", browser.list_links),
    Tool("close_browser", "Close the browser session", "{}", browser.close_browser),
]}

# Tools that take no arguments at all.
NO_ARG_TOOLS = frozenset(name for name, tool in TOOLS.items() if tool.example_args == "{}")


def list_tool_names():
    return list(TOOLS)


def tools_prompt():
    lines = ["Tools (use these names exactly):"]
    for tool in TOOLS.values():
        lines.append(f"- {tool.name} — {tool.description}. Action Input: {tool.example_args}")
    return "\n".join(lines)


def only_known_arguments(function, args):
    """A model may add arguments the tool does not have. Drop them instead of failing."""
    known = inspect.signature(function).parameters
    return {key: value for key, value in (args or {}).items() if key in known}


def dispatch(name, args=None, approved=False):
    tool = TOOLS.get(name)
    if tool is None:
        return f"Error: unknown tool {name!r}. Known tools: {', '.join(TOOLS)}"
    args = args or {}
    if not approved:
        reason = needs_approval(name, args)
        if reason:
            return f"BLOCKED: {reason}"
    try:
        result = tool.run(**only_known_arguments(tool.run, args))
    except TypeError as exc:
        return f"Error: bad arguments for {name}: {exc}"
    except Exception as exc:
        return f"Error: {type(exc).__name__}: {exc}"
    return str(result) if result is not None else ""
