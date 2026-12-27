"""Messages that need no model at all. A small one reads "nvm" as a program name."""

import re

from backend.agent.small_talk import small_talk_reply

NEVER_MIND = re.compile(r"^\W*(nvm|never ?mind|forget (it|that)|leave it)\W*$", re.IGNORECASE)
NOTHING_SAID = re.compile(r"^\W*((tell|show|give) me|i want|can you|could you|please|help me)?\W*$", re.IGNORECASE)


def quick_reply(message):
    """The reply, or "" when the message needs real work."""
    if NEVER_MIND.match(message):
        return "No problem. Tell me when you need something."
    if NOTHING_SAID.match(message):
        return "What would you like me to do? You can ask a question, or type /help to see what I can do."
    return small_talk_reply(message)
