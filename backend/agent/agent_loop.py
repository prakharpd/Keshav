"""
IPC adapter around DesktopAgent.

Flask consumes the event stream:
  thought → tool_call → tool_result → (browser_frame) → answer → done
"""

from __future__ import annotations

from typing import Any, Iterator

from backend.agent.core import DesktopAgent

_agent = DesktopAgent()


def ask_assistant_events(user_message: str, mode: str = "") -> Iterator[dict[str, Any]]:
    yield from _agent.run(user_message, mode)


def resume_assistant_events(approved: bool) -> Iterator[dict[str, Any]]:
    yield from _agent.resume(approved)


def ask_assistant(user_message: str, mode: str = "") -> str:
    """Blocking helper: run the loop and return the final answer text."""
    answer = ""
    for event in ask_assistant_events(user_message, mode):
        kind = event.get("type")
        if kind == "answer":
            answer = event.get("text") or ""
        elif kind == "approval_needed":
            answer = (
                f"I need your OK before running `{event.get('name')}`.\n"
                f"{event.get('reason')}\n"
                "Approve in the UI, or send a new message to cancel."
            )
        elif kind == "error" and not answer:
            answer = event.get("text") or "Something went wrong."
    return answer or "I wasn't able to finish that."


def agent_has_pending() -> bool:
    return _agent.has_pending()
