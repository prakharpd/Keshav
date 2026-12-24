"""The picture tool: finds pictures, saves them and shows them."""

import re

from backend.tools.base import Result
from backend.web.pictures import MAX_PICTURES, save_pictures

DEFAULT_COUNT = 3
NUMBERS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4}
ASKING = re.compile(r"^(show me |find |get |download )?(a |an |one |two |three |four |some |\d+ )?"
                    r"(pictures?|images?|photos?|pics?|wallpapers?)( of)?\s*", re.IGNORECASE)


def wanted_count(message):
    found = re.search(r"\b(\d+|a|an|one|two|three|four)\b[^.?!]{0,20}\b(picture|image|photo|pic|wallpaper)", message, re.I)
    if not found:
        return DEFAULT_COUNT
    word = found.group(1).lower()
    return max(1, min(MAX_PICTURES, NUMBERS.get(word) or int(word)))


def find_pictures(args, turn):
    subject = ASKING.sub("", (args["input"] or turn.request).strip()).strip(" .?!") or turn.request
    names = save_pictures(subject, wanted_count(turn.message))
    if not names:
        return Result("No pictures", ok=False, reply=f"I could not get pictures of {subject} just now.")
    shown = "\n".join(f"![{subject}](/downloads/{name})" for name in names)
    return Result(f"Saved {len(names)} pictures", reply=f"Here are {len(names)} pictures of {subject}:\n\n{shown}")
