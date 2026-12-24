"""Shared pieces for every flow: the turn object and the events the UI understands."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from backend.llm.base import LLM
from backend.llm.profile import Profile


@dataclass
class Turn:
    """Everything a flow needs for one user message."""

    message: str
    history: list[dict[str, str]]  # earlier user/assistant messages
    llm: LLM
    profile: Profile
    today: str = field(default_factory=lambda: datetime.now().strftime("%A, %d %B %Y"))


@dataclass
class Route:
    """One job the assistant will do for a message."""

    mode: str = "chat"
    query: str = ""  # keywords to search the web
    ask: str = ""  # this job as a full sentence that makes sense alone
    store: str = ""
    count: int = 0  # pictures wanted
    url: str = ""  # a web address the user gave
    how: str = ""  # why this route was chosen (shown in the trace)


# --- events (the UI already understands these) -------------------------------

def thought(text: str) -> dict[str, Any]:
    return {"type": "thought", "text": text}


def tool_call(name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"type": "tool_call", "name": name, "args": args or {}}


def tool_result(name: str, text: str, limit: int = 800) -> dict[str, Any]:
    return {"type": "tool_result", "name": name, "result": (text or "")[:limit]}


def answer(text: str) -> dict[str, Any]:
    return {"type": "answer", "text": text}


def error(text: str) -> dict[str, Any]:
    return {"type": "error", "text": text}


def done() -> dict[str, Any]:
    return {"type": "done"}


def browser_frame() -> dict[str, Any] | None:
    """The live browser picture for the chat UI, if a page is open."""
    from backend.browser import browser_frame_event

    return browser_frame_event(None)


# --- small helpers -------------------------------------------------------------

_URL_RE = re.compile(r"https?://[^\s<>\"')\]]+", re.IGNORECASE)


def urls_in(text: str) -> list[str]:
    return [u.rstrip(".,;:!?") for u in _URL_RE.findall(text or "")]


def recent_context(history: list[dict[str, str]], limit_chars: int = 700) -> str:
    """The last couple of messages as plain text, so 'it' and 'that' can be understood."""
    lines: list[str] = []
    for item in history[-4:]:
        role = "User" if item.get("role") == "user" else "Assistant"
        text = re.sub(r"\s+", " ", item.get("content") or "").strip()
        if text:
            lines.append(f"{role}: {text[:300]}")
    text = "\n".join(lines)
    return text[-limit_chars:]
