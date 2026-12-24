"""
Every model can hold only so much text. When a server says the prompt is too
long, the longest message is cut and it is tried again.
"""

import re

# the different ways servers say it
TOO_LONG = re.compile(r"context (length|window|size)|maximum context|prompt is (too long|longer)|input.{0,20}too long|"
                      r"too many (input )?tokens|reduce (the length|your message)|request too large", re.IGNORECASE)
KEEP = 0.6
END_SHARE = 0.15  # the end often repeats the question, so some of it always stays


def too_long(problem):
    return bool(TOO_LONG.search(str(problem)))


def shortened(messages):
    """The same messages, with the middle of the longest one taken out."""
    place = max(range(len(messages)), key=lambda i: len(messages[i]["content"]))
    text = messages[place]["content"]
    room = int(len(text) * KEEP)
    end = int(room * END_SHARE)
    cut = text[:room - end] + "\n…\n" + text[len(text) - end:]
    return messages[:place] + [dict(messages[place], content=cut)] + messages[place + 1:]
