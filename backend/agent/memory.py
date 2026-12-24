"""Facts the person asked to have remembered, kept in support/memory.md."""

from backend import config
from backend.tools.base import Result, Tool
from backend.tools.words import words

FILE = config.SUPPORT_DIR / "memory.md"


def facts():
    try:
        lines = FILE.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    return [line[2:] for line in lines if line.startswith("- ")]


def store(items):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text("".join(f"- {item}\n" for item in items), encoding="utf-8")


def remember(fact):
    store(facts() + [" ".join(fact.split())])


def forget(number):
    """Removes fact number 1, 2, ... and returns it, or "" if there is none."""
    items = facts()
    if not 0 < number <= len(items):
        return ""
    gone = items.pop(number - 1)
    store(items)
    return gone


def as_notes():
    items = facts()
    if not items:
        return ""
    return "\n\nThings the user asked you to remember:\n" + "\n".join(f"- {item}" for item in items)


def run_remember(args, turn):
    fact = (args["input"] or turn.request).strip()
    remember(fact)
    return Result(f"Remembered: {fact}", reply=f"I will remember this: {fact}")


TOOL = Tool("remember", "keep a fact about the user for later chats", run_remember,
            offer=lambda turn: bool(words("remember|don'?t forget|note that|keep in mind|from now on").search(turn.message)))
