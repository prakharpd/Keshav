"""
The assistant's "memory" of the conversation.

This is just a plain Python list in server memory, so it resets
whenever you restart the server, and it's shared by anyone using this
app (fine for a personal, single-user beginner project).

Only the last few exchanges are kept (see MAX_HISTORY_PAIRS) — a proper
fix (per-user history, persisted to disk, etc.) is planned for later.
"""

MAX_HISTORY_PAIRS = 4  # how many past user+assistant exchanges to remember
MAX_HISTORY_MESSAGES = MAX_HISTORY_PAIRS * 2

_history = []


def add_user_message(text):
    _history.append({"role": "user", "content": text})


def add_assistant_message(text):
    _history.append({"role": "assistant", "content": text})
    _trim()


def _trim():
    """Drop the oldest pair(s) once we're storing more than
    MAX_HISTORY_PAIRS exchanges.

    Only called after the assistant's reply (never after the user's
    message) so a turn in progress can never see a dangling assistant
    message with no question in front of it — the trim always removes
    whole pairs, right after a pair just completed."""
    if len(_history) > MAX_HISTORY_MESSAGES:
        del _history[: len(_history) - MAX_HISTORY_MESSAGES]


def get_history():
    return _history


def clear():
    _history.clear()
