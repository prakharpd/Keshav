"""
Anthropic's Messages API. Structurally the most different provider here:
the system prompt is a top-level field (not a message), assistant/tool
turns are lists of typed content blocks instead of plain strings, and a
tool result is a "tool_result" block correlated to its call by
tool_use_id rather than a flat tool_call_id field.
"""

import requests

from backend.agent.providers import tool_schema
from backend.tools.registry import TOOLS

BASE_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"
MAX_TOKENS = 4096
MAX_TOKENS_PLAIN = 1024


def _headers(api_key: str) -> dict:
    return {
        "x-api-key": api_key,
        "anthropic-version": API_VERSION,
        "Content-Type": "application/json",
    }


def call_llm(messages, model: str, api_key: str):
    system, converted = _convert_messages(messages)
    response = requests.post(
        BASE_URL,
        headers=_headers(api_key),
        json={
            "model": model,
            "max_tokens": MAX_TOKENS,
            "system": system,
            "tools": tool_schema.to_anthropic_tools(TOOLS),
            "messages": converted,
        },
        timeout=120,
    )
    response.raise_for_status()
    return _normalize_response(response.json())


def ask_llm_plain(prompt: str, model: str, api_key: str) -> str:
    response = requests.post(
        BASE_URL,
        headers=_headers(api_key),
        json={
            "model": model,
            "max_tokens": MAX_TOKENS_PLAIN,
            "messages": [{"role": "user", "content": prompt}],
        },
        timeout=120,
    )
    response.raise_for_status()
    for block in response.json().get("content", []):
        if block.get("type") == "text":
            return block["text"]
    return ""


def _convert_messages(messages):
    """Canonical messages (Ollama/OpenAI-shaped) -> Anthropic's own shape.
    Pulls the system message out into its own return value, and merges
    every tool result from one step into a single "user" turn — Anthropic's
    docs are explicit that splitting them across messages discourages the
    model from making parallel tool calls."""
    system = None
    converted = []
    pending_tool_results = []

    def flush_tool_results():
        if pending_tool_results:
            converted.append({"role": "user", "content": list(pending_tool_results)})
            pending_tool_results.clear()

    for msg in messages:
        role = msg["role"]

        if role == "system":
            system = msg.get("content", "")
            continue

        if role == "tool":
            pending_tool_results.append({
                "type": "tool_result",
                "tool_use_id": msg.get("tool_call_id"),
                "content": msg.get("content", ""),
            })
            continue

        flush_tool_results()

        if role == "assistant" and msg.get("tool_calls"):
            content = []
            if msg.get("content"):
                content.append({"type": "text", "text": msg["content"]})
            for call in msg["tool_calls"]:
                content.append({
                    "type": "tool_use",
                    "id": call.get("id"),
                    "name": call["function"]["name"],
                    "input": call["function"].get("arguments") or {},
                })
            converted.append({"role": "assistant", "content": content})
        else:
            converted.append({"role": role, "content": msg.get("content", "")})

    flush_tool_results()
    return system, converted


def _normalize_response(data):
    text = ""
    tool_calls = []
    for block in data.get("content", []):
        if block.get("type") == "text":
            text += block["text"]
        elif block.get("type") == "tool_use":
            tool_calls.append({
                "id": block["id"],
                "function": {"name": block["name"], "arguments": block.get("input") or {}},
            })

    message = {"role": "assistant", "content": text}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return message
