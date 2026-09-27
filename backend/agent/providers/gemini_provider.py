"""
Google's Gemini generateContent API. Roles are "user"/"model" instead of
"user"/"assistant", a turn's text lives in a "parts" list instead of a
plain string, and the system prompt is a top-level systemInstruction
field. A function call/result is correlated by an "id" the same way
OpenAI/Anthropic use tool_call_id — but the result also needs the
function's *name*, which the canonical tool-result message doesn't
carry, so this module keeps its own id -> name map while converting.
"""

import requests

from backend.agent.providers import tool_schema
from backend.tools.registry import TOOLS

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


def _headers(api_key: str) -> dict:
    return {"x-goog-api-key": api_key, "Content-Type": "application/json"}


def call_llm(messages, model: str, api_key: str):
    system, contents = _convert_messages(messages)
    body = {"contents": contents, "tools": tool_schema.to_gemini_tools(TOOLS)}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}

    response = requests.post(
        f"{BASE_URL}/{model}:generateContent",
        headers=_headers(api_key),
        json=body,
        timeout=120,
    )
    response.raise_for_status()
    return _normalize_response(response.json())


def ask_llm_plain(prompt: str, model: str, api_key: str) -> str:
    response = requests.post(
        f"{BASE_URL}/{model}:generateContent",
        headers=_headers(api_key),
        json={"contents": [{"role": "user", "parts": [{"text": prompt}]}]},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["candidates"][0]["content"]["parts"][0]["text"]


def _convert_messages(messages):
    """Canonical messages (Ollama/OpenAI-shaped) -> Gemini's contents/parts
    shape. Merges every function result from one step into a single "user"
    turn, matching Anthropic's requirement for parallel tool calls."""
    system = None
    contents = []
    pending_responses = []
    id_to_name = {}

    def flush_responses():
        if pending_responses:
            contents.append({"role": "user", "parts": list(pending_responses)})
            pending_responses.clear()

    for msg in messages:
        role = msg["role"]

        if role == "system":
            system = msg.get("content", "")
            continue

        if role == "tool":
            call_id = msg.get("tool_call_id")
            function_response = {
                "name": id_to_name.get(call_id, ""),
                "response": {"content": msg.get("content", "")},
            }
            if call_id is not None:
                function_response["id"] = call_id
            pending_responses.append({"functionResponse": function_response})
            continue

        flush_responses()

        if role == "assistant" and msg.get("tool_calls"):
            parts = []
            if msg.get("content"):
                parts.append({"text": msg["content"]})
            for call in msg["tool_calls"]:
                call_id = call.get("id")
                name = call["function"]["name"]
                if call_id is not None:
                    id_to_name[call_id] = name
                function_call = {"name": name, "args": call["function"].get("arguments") or {}}
                if call_id is not None:
                    function_call["id"] = call_id
                parts.append({"functionCall": function_call})
            contents.append({"role": "model", "parts": parts})
        else:
            gemini_role = "model" if role == "assistant" else "user"
            contents.append({"role": gemini_role, "parts": [{"text": msg.get("content", "")}]})

    flush_responses()
    return system, contents


def _normalize_response(data):
    text = ""
    tool_calls = []
    parts = data["candidates"][0]["content"].get("parts", [])
    for part in parts:
        if "text" in part:
            text += part["text"]
        elif "functionCall" in part:
            fc = part["functionCall"]
            tool_calls.append({
                "id": fc.get("id") or f"call_{len(tool_calls)}",
                "function": {"name": fc["name"], "arguments": fc.get("args") or {}},
            })

    message = {"role": "assistant", "content": text}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return message
