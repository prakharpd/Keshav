"""
/check: how well does the current model pick tools? Runs sample messages
through the same decision path the chat uses. Nothing is executed.
"""

import time

from backend.agent.loop import next_step
from backend.agent.session import Session
from backend.agent.turn import Turn


def earlier(user, reply, files=()):
    return [{"user": user, "reply": reply, "listed": [], "files": list(files), "undo": []}]


JAPAN = earlier("who is the pm of japan", "Sanae Takaichi is the prime minister of Japan.")
LIST = earlier("create shopping.txt with milk", "Created shopping.txt", ["shopping.txt"])
CASES = (
    ([], "who is the prime minister of japan?", "web_search"),
    ([], "what is the latest version of python", "web_search"),
    ([], "thanks, that was helpful", "reply"),
    ([], "write me a short poem about rain", "reply"),
    ([], "explain how a car engine works", "reply"),
    ([], "what is the weather in Delhi", "weather"),
    ([], "create shopping.txt with milk and eggs", "write_file"),
    (LIST, "add bread to it", "edit_file"),
    (LIST, "what is in that file", "read_file"),
    (JAPAN, "how old is she", "web_search"),
    ([], "show me two pictures of tigers", "find_images"),
    ([], "price of iphone 16 on amazon", "shop_price"),
)


def run_check(llm):
    """A short report in markdown."""
    session = Session(path=None)
    misses, started = [], time.time()
    for history, message, wanted in CASES:
        session.turns = history
        choice = next_step(Turn(message, session, llm))
        picked = choice[0].name if choice else "reply"
        if picked != wanted:
            misses.append(f"- “{message}”: chose {picked}, wanted {wanted}")
    seconds = (time.time() - started) / len(CASES)
    report = (f"**{llm.model}** ({llm.provider}, treated as {llm.limits.tier}) picked the right tool "
              f"**{len(CASES) - len(misses)} of {len(CASES)}** times, {seconds:.1f} seconds each.")
    return report + ("\n\nMisses:\n" + "\n".join(misses) if misses else "")
