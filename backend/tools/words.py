"""Small word lists the code uses to decide which tools make sense for a message."""

import re


def words(choices):
    return re.compile(r"\b(" + choices + r")\b", re.IGNORECASE)


ENDINGS = "txt|md|py|js|json|csv|html|css|yml|yaml|log|ini|toml|xml|pdf"
FILE_NAME = re.compile(r"[\w\-./\\]*[\w\-]\.(?:" + ENDINGS + r")\b", re.IGNORECASE)
FILE = re.compile(r"\b(files?|folder|directory|notes?|list)\b|" + FILE_NAME.pattern, re.IGNORECASE)
LINK = re.compile(r"https?://\S+|\b(?:[a-z0-9\-]+\.)+(?:com|org|net|io|in|ai|dev|edu|gov|co|uk|jp|info|app)\b(?:/\S*)?",
                  re.IGNORECASE)
CREATE = words("create|make|write|save|new")
ADD = words("add|append|put|edit|change|update|replace|remove|delete|jot")
POINTS_BACK = words("it|that|this|them|those|these|there|same")


def changes(message):
    """True when the person asks for something to be written or changed."""
    return bool(CREATE.search(message) or ADD.search(message))
