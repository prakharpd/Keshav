"""
A site that will not let the browser in: say so in plain words and remember
it, so the next search does not knock there again.
"""

import re

from backend.tools.base import Result
from backend.web.blocked import block_reason, remember_block
from backend.web.text import host_of

ADDRESS = re.compile(r"https?://[^\s\"']+")
MOST_ERROR = 200


def refusal(url, error):
    """A result that says the site said no, or None when the error is something else."""
    reason = block_reason(error)
    if not reason:
        return None
    host = host_of(url)
    if host:
        remember_block(host, reason)
    name = host or "That site"
    return Result(f"{name} {reason}", ok=False, reply=f"{name} {reason}, so I can't read it.", try_elsewhere=name)


def failed(tool, problem):
    """What a tool gives back when it raised an error. Only the first line, not Playwright's call log."""
    error = (str(problem).splitlines() or [repr(problem)])[0][:MOST_ERROR]
    found = ADDRESS.search(error)
    refused = refusal(found.group(0) if found else "", error)
    return refused or Result(f"{tool.name} failed: {error}", ok=False, reply=f"I could not do that: {error}")
