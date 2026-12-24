"""A pretend model for tests: it returns the replies we give it, in order."""

import json

from backend.agent.common import Turn
from backend.llm.base import LLM
from backend.llm.profile import get_profile


class ScriptedLLM(LLM):
    """A dict reply is returned as JSON text."""

    provider = "fake"

    def __init__(self, replies):
        super().__init__(model="fake")
        self.replies = list(replies)
        self.prompts = []

    def _complete(self, messages, *, temperature, max_tokens, json_schema, stop=None):
        self.prompts.append(messages)
        reply = self.replies.pop(0) if self.replies else ""
        return json.dumps(reply) if isinstance(reply, dict) else reply


def make_turn(llm, message, history=None, today=None):
    turn = Turn(message=message, history=history or [], llm=llm, profile=get_profile("ollama", "qwen3:1.7b"))
    if today:
        turn.today = today
    return turn


def job(mode, query="", count=0, store="", ask=""):
    """One job of the model's plan."""
    return {"mode": mode, "ask": ask, "query": query, "store": store, "count": count}


def plan(*jobs):
    return {"steps": list(jobs)}
