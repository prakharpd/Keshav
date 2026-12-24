"""
DesktopAgent: one harness for every model.

    message -> router (a short plan) -> flows -> one answer

The model only decides what to do and writes sentences. Code owns the
facts: search results, page text, prices, file names, source links.
"""

import traceback

from backend.agent.common import Turn, done, error
from backend.agent.dispatch import run_plan
from backend.agent.router import route
from backend.llm import LLMError, active_profile, get_llm
from backend.memory.conversation_memory import add_assistant_message, add_user_message, get_history

LONG_MESSAGE = 1200


def short_history():
    """Earlier messages, each shortened so a long report does not fill the model's memory."""
    out = []
    for entry in get_history():
        role, text = entry.get("role"), (entry.get("content") or "").strip()
        if role in ("user", "assistant") and text:
            out.append({"role": role, "content": text if len(text) <= LONG_MESSAGE else text[:LONG_MESSAGE] + " …"})
    return out


class DesktopAgent:
    """One in-process agent. A paused tool loop (waiting for approval) lives on this object."""

    def __init__(self):
        self._react = None
        self._asked = ""  # the user message of the paused turn

    def has_pending(self):
        return self._react is not None and self._react.pending is not None

    def cancel_pending(self):
        self._react = None

    def run(self, user_message, mode=""):
        self._react = None
        self._asked = user_message
        try:
            llm = get_llm()
            profile = active_profile()
        except LLMError as exc:
            yield error(str(exc))
            yield done()
            return
        turn = Turn(message=user_message, history=short_history(), llm=llm, profile=profile)
        try:
            steps = route(turn, mode)
            yield from self._remember(run_plan(turn, steps, self._keep), user_message)
        except LLMError as exc:
            yield error(str(exc))
            yield done()
        except Exception as exc:  # a bug in one flow must not kill the chat
            traceback.print_exc()
            yield error(f"Something went wrong: {type(exc).__name__}: {exc}")
            yield done()

    def resume(self, approved):
        react = self._react
        if react is None or react.pending is None:
            yield error("Nothing is waiting for approval.")
            yield done()
            return
        try:
            yield from self._remember(react.resume(approved), self._asked)
        except Exception as exc:
            yield error(f"Something went wrong: {type(exc).__name__}: {exc}")
            yield done()

    def _keep(self, react):
        self._react = react

    def _remember(self, events, user_message):
        """Pass events through; when the final answer appears, save the exchange to memory."""
        for event in events:
            if event.get("type") == "answer":
                add_user_message(user_message)
                add_assistant_message(event.get("text") or "")
            yield event
