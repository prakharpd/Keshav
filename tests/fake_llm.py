"""A model that answers from a script, so the tests need no model server."""

from backend.agent.session import Session
from backend.agent.turn import Turn
from backend.llm.limits import TIERS


class FakeLLM:
    def __init__(self, choices=(), writes=(), tier="small"):
        self.choices, self.writes = list(choices), list(writes)
        self.limits = TIERS[tier]
        self.seen = []  # every list of messages it was sent

    def choose(self, messages, schema, max_tokens=300):
        self.seen.append(messages)
        return self.choices.pop(0)

    def write(self, messages, max_tokens=0):
        self.seen.append(messages)
        return self.writes.pop(0)

    def stream(self, messages, max_tokens=0):
        yield self.write(messages)


def make_turn(llm=None, message="hello", session=None):
    return Turn(message, session or Session(path=None), llm or FakeLLM())


def pick(tool, request="", text=""):
    """What the model says when it chooses a tool."""
    return {"request": request, "tool": tool, "input": text}
