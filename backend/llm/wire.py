"""
Small helpers for talking to a model server: messages, errors, streaming lines.
"""


from typing import Any, Iterator

import requests


def normalize_messages(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, str]]]:
    """Split into (system text, alternating user/assistant turns).

    Some APIs (Anthropic, Gemini) reject two user messages in a row or a
    conversation that starts with the assistant. This makes every history safe.
    """
    system_parts: list[str] = []
    turns: list[dict[str, str]] = []
    for message in messages or []:
        role = (message.get("role") or "user").lower()
        content = str(message.get("content") or "").strip()
        if not content:
            continue
        if role == "system":
            system_parts.append(content)
            continue
        if role not in ("user", "assistant"):
            role = "user"
        if turns and turns[-1]["role"] == role:
            turns[-1]["content"] += "\n\n" + content
        else:
            turns.append({"role": role, "content": content})
    if not turns or turns[0]["role"] != "user":
        turns.insert(0, {"role": "user", "content": "(conversation start)"})
    return "\n\n".join(system_parts), turns


def error_text(response: requests.Response) -> str:
    """Pull a short, readable message out of an error response."""
    try:
        data = response.json()
    except ValueError:
        return (response.text or response.reason or "")[:300]
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            return str(err.get("message") or err)[:300]
        if err:
            return str(err)[:300]
        if data.get("message"):
            return str(data["message"])[:300]
    return str(data)[:300]


def iter_sse(response: requests.Response) -> Iterator[str]:
    """Yield the `data:` payload of every server-sent event line."""
    response.encoding = "utf-8"  # requests would guess latin-1 and garble emoji/accents
    for raw in response.iter_lines(decode_unicode=True):
        if not raw:
            continue
        line = raw.strip()
        if line.startswith("data:"):
            yield line[5:].strip()
