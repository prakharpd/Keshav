"""
After a site says no, the next step is a web search, which reads other sites.
Code makes this step, so a small model is not asked what to do.
"""

from backend.tools.registry import all_tools


def other_sites(turn):
    """(tool, the choice) for that search, or None when no site said no or it was already tried."""
    if not turn.steps or not turn.steps[-1][2].try_elsewhere:
        return None
    if any(name == "web_search" for name, _args, _result in turn.steps):
        return None
    search = next((tool for tool in all_tools() if tool.name == "web_search"), None)
    return (search, {"tool": "web_search", "input": turn.request}) if search else None
