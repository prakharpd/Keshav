"""
Plain-text ReAct parser for small local models.

The model writes Thought / Action / Action Input (or a JSON envelope).
No LangChain objects — the DesktopAgent loop consumes a dict.
"""


import json
import re
from typing import Any

from backend.agent.react_args import coerce_args, is_control_token_only
from backend.mcp.mcp_server import list_tool_names


def _parse_json_envelope(text: str) -> dict[str, Any] | None:
    stripped = text.strip()
    fenced = re.fullmatch(
        r"```(?:json)?[ \t]*\r?\n(.*?)\r?\n```",
        stripped,
        re.DOTALL | re.IGNORECASE,
    )
    if fenced:
        stripped = fenced.group(1).strip()
    if not stripped.startswith("{"):
        return None
    try:
        payload = json.loads(stripped)
    except (json.JSONDecodeError, TypeError):
        return None
    return payload if isinstance(payload, dict) else None


def parse_react(text: str) -> dict[str, Any]:
    """Parse a ReAct text or JSON reply into thought / action / final_answer."""
    result: dict[str, Any] = {
        "thought": "",
        "action": "",
        "action_input": {},
        "final_answer": "",
    }
    body = text or ""

    envelope = _parse_json_envelope(body)
    if envelope is not None:
        thought = envelope.get("thought") or envelope.get("Thought") or ""
        action = envelope.get("action") or envelope.get("Action") or ""
        final = envelope.get("final_answer") or envelope.get("Final Answer") or ""
        raw_input = envelope.get("action_input", envelope.get("Action Input", {}))
        result["thought"] = thought.strip() if isinstance(thought, str) else ""
        result["action"] = action.strip() if isinstance(action, str) else ""
        result["final_answer"] = final.strip() if isinstance(final, str) else ""
        if result["final_answer"]:
            result["action"] = ""
            return result
        if result["action"]:
            result["action_input"] = coerce_args(result["action"], raw_input)
        return result

    thought_match = re.search(
        r"Thought:\s*(.+?)(?=\nAction:|\nFinal Answer:|\Z)",
        body,
        re.DOTALL | re.IGNORECASE,
    )
    if thought_match:
        result["thought"] = thought_match.group(1).strip()

    final_match = re.search(r"Final Answer:\s*(.+)", body, re.DOTALL | re.IGNORECASE)
    if final_match:
        result["final_answer"] = final_match.group(1).strip()
        return result

    action_match = re.search(r"Action:\s*([A-Za-z0-9_]+)", body, re.IGNORECASE)
    if action_match:
        result["action"] = action_match.group(1).strip()

    input_match = re.search(
        r"Action Input:\s*(.+?)(?=\n\n|\nThought:|\Z)",
        body,
        re.DOTALL | re.IGNORECASE,
    )
    raw_input: Any = input_match.group(1).strip() if input_match else {}
    if result["action"]:
        result["action_input"] = coerce_args(result["action"], raw_input)
    return result


def is_known_tool(name: str) -> bool:
    return name in set(list_tool_names())


def parsed_to_step(parsed: dict[str, Any], *, raw_text: str = "") -> dict[str, Any]:
    """Normalize a parse into {kind: final|tool|text, ...}."""
    action = (parsed.get("action") or "").strip()
    final = (parsed.get("final_answer") or "").strip()
    args = parsed.get("action_input") or {}

    if final:
        return {"kind": "final", "text": final, "thought": parsed.get("thought") or ""}

    if action and is_known_tool(action) and not is_control_token_only(args):
        return {
            "kind": "tool",
            "name": action,
            "args": args if isinstance(args, dict) else {},
            "thought": parsed.get("thought") or "",
        }

    return {
        "kind": "text",
        "text": final or (raw_text or "").strip() or (parsed.get("thought") or ""),
        "thought": parsed.get("thought") or "",
    }
