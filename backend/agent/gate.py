"""
Which tools the model may choose from right now.

Code decides this, so a small model sees a short list and cannot pick
something that makes no sense. A large model is trusted with more.
"""

import re

from backend.agent.enough import CHANGERS, FIND_THEN_SAVE
from backend.agent.must import has_to_look_up, only_tool
from backend.tools.base import Tool
from backend.tools.registry import all_tools
from backend.tools.words import FILE, changes

REPLY = Tool("reply", "just talk: greetings, thanks, opinions, writing text, explaining how something works, "
                      "questions about this chat", None)
FILLER = (r"(?:hi|hii+|hello|hey|yo|thanks?(?: you| a lot)?|thx|ok(?:ay)?|cool|nice|great|good (?:morning|night|evening)|"
          r"lol|haha+|hmm+|bye|yes|no|yep|nope|sup)")
SMALL_TALK = re.compile(rf"^\W*(?:{FILLER}\b\W*)+$", re.IGNORECASE)  # "hmm ok" too: nothing to look up
SMALL_LIST = 7
# safe to offer a large model even when no word points at them
SAFE_FOR_LARGE = {"open_page", "read_file", "list_files", "weather", "calculate", "find_images", "shop_price"}
ON_A_PAGE = {"click_on", "type_into", "go_back", "read_page"}  # once it has opened a page itself


def narrowed(turn, tools):
    """Takes away tools that would be a mistake at this point."""
    best = only_tool(turn)
    if best and best not in turn.used():
        return [tool for tool in tools if tool.name == best]
    if not turn.steps and FIND_THEN_SAVE.search(turn.message):
        tools = [tool for tool in tools if tool.name not in CHANGERS]
    elif turn.used() and not CHANGERS & turn.used() and changes(turn.message) and FILE.search(turn.message):
        tools = [tool for tool in tools if tool.name in CHANGERS]  # only the saving is left
    return tools


def trusted(turn, tool):
    """Extra tools for a large model, which plans its own steps."""
    if turn.limits.tier != "large":
        return False
    opened = {"open_page", "search_site", "web_search"} & turn.used()
    return tool.name in SAFE_FOR_LARGE or bool(opened and tool.name in ON_A_PAGE)


def offered(turn):
    if SMALL_TALK.match(turn.message):
        return [REPLY]
    tools = [tool for tool in all_tools() if tool.offer is None or tool.offer(turn) or trusted(turn, tool)]
    if turn.limits.tier != "large":
        tools = narrowed(turn, tools)
    if turn.limits.tier == "small":
        tools = [tool for tool in tools if tool.name not in turn.used()][:SMALL_LIST]  # one success each
    if not turn.steps and tools and has_to_look_up(turn):
        return tools
    return [REPLY] + tools
