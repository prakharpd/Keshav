"""
Model adapter for the desktop harness.

Ollama small/local models speak plain-text ReAct over HTTP.
Cloud APIs speak native JSON tool calls via LangChain.
Both return the same ModelTurn the agent loop consumes.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Iterator

import requests

from backend.agent import config, provider_state
from backend.agent.model_profile import JSON_TOOL_PROVIDERS, get_model_profile
from backend.agent.react_tools import parse_react, parsed_to_step

_TIMEOUT = 120


@dataclass
class ModelTurn:
    raw: str
    step: dict[str, Any]
    tool_call_id: str = ""
    extra_tool_calls: list[dict[str, Any]] = field(default_factory=list)


def _model_name() -> str:
    return provider_state.get_active_model() or config.MODEL


def _looks_like_qwen3(model: str) -> bool:
    return "qwen3" in (model or "").lower() or "qwen2.5" in (model or "").lower()


def _payload(messages: list[dict[str, str]], *, stream: bool, profile=None) -> dict[str, Any]:
    model = _model_name()
    profile = profile or get_model_profile()
    body: dict[str, Any] = {
        "model": model,
        "messages": _ollama_messages(messages),
        "stream": stream,
        "options": {
            "temperature": profile.temperature,
            "num_ctx": profile.num_ctx,
            "num_predict": profile.num_predict,
        },
    }
    # Qwen3 otherwise burns the whole reply on <think> ... </think>.
    if profile.disable_think or _looks_like_qwen3(model):
        body["think"] = False
    return body


def _ollama_messages(messages: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Ollama chat only wants role + content strings."""
    out: list[dict[str, str]] = []
    for message in messages:
        role = message.get("role") or "user"
        content = message.get("content") or ""
        if role == "tool":
            name = message.get("name") or "tool"
            out.append({"role": "user", "content": f"Observation ({name}):\n{content}"})
            continue
        if role == "assistant" and message.get("tool_calls") and not content:
            calls = message["tool_calls"]
            first = calls[0] if calls else {}
            content = (
                f"Action: {first.get('name') or ''}\n"
                f"Action Input: {json.dumps(first.get('args') or {})}"
            )
        if role not in {"system", "user", "assistant"}:
            role = "user"
        out.append({"role": role, "content": str(content)})
    return out


def chat(messages: list[dict[str, str]]) -> str:
    """One complete chat turn. Returns assistant text (think tags stripped)."""
    return complete(messages, allow_tools=False).raw


def chat_stream(messages: list[dict[str, str]]) -> Iterator[str]:
    """Yield content deltas from Ollama's streaming /api/chat."""
    with requests.post(
        config.API_URL,
        json=_payload(messages, stream=True),
        timeout=_TIMEOUT,
        stream=True,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines(decode_unicode=True):
            if not line:
                continue
            try:
                chunk = json.loads(line)
            except json.JSONDecodeError:
                continue
            piece = ((chunk.get("message") or {}).get("content")) or ""
            if piece:
                yield piece


def ask_llm_plain(prompt: str) -> str:
    """One tool-free completion — planning and report writing in research mode."""
    turn = complete([{"role": "user", "content": prompt}], allow_tools=False)
    if turn.step.get("kind") == "final":
        return (turn.step.get("text") or turn.raw or "").strip()
    return (turn.raw or "").strip()


def ask_llm_verify(prompt: str) -> str:
    """Verify step in research mode; same model call, different prompt upstream."""
    return ask_llm_plain(prompt)


def strip_think(text: str) -> str:
    cleaned = re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"</?think>", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def _strip_think(text: str) -> str:
    return strip_think(text)


def turn_from_react(raw: str) -> ModelTurn:
    cleaned = strip_think(raw)
    parsed = parse_react(cleaned)
    step = parsed_to_step(parsed, raw_text=cleaned)
    return ModelTurn(raw=cleaned, step=step)


def turn_from_tool_calls(
    tool_calls: list[dict[str, Any]],
    content: str = "",
) -> ModelTurn:
    if not tool_calls:
        text = strip_think(content)
        return ModelTurn(raw=text, step={"kind": "final", "text": text, "thought": ""})
    first = tool_calls[0]
    name = (first.get("name") or "").strip()
    args = first.get("args") if isinstance(first.get("args"), dict) else {}
    call_id = str(first.get("id") or f"call_{name or 'tool'}")
    extras = tool_calls[1:]
    if not name:
        text = strip_think(content)
        return ModelTurn(raw=text, step={"kind": "final", "text": text, "thought": ""})
    return ModelTurn(
        raw=strip_think(content),
        step={"kind": "tool", "name": name, "args": args or {}, "thought": ""},
        tool_call_id=call_id,
        extra_tool_calls=extras,
    )


def complete(messages: list[dict[str, Any]], *, allow_tools: bool = True) -> ModelTurn:
    """One model step. Same ModelTurn for Ollama ReAct and cloud JSON tools."""
    profile = get_model_profile()
    provider = (provider_state.ACTIVE_PROVIDER or "ollama").strip().lower()
    if allow_tools and profile.style == "json_tools" and provider in JSON_TOOL_PROVIDERS:
        return _complete_json_tools(messages)
    if provider in JSON_TOOL_PROVIDERS:
        return _complete_cloud_text(messages)
    return _complete_ollama(messages, profile)


def _complete_ollama(messages: list[dict[str, Any]], profile) -> ModelTurn:
    response = requests.post(
        config.API_URL,
        json=_payload(messages, stream=False, profile=profile),
        timeout=_TIMEOUT,
    )
    response.raise_for_status()
    data = response.json()
    message = data.get("message") or {}
    content = message.get("content") or ""
    return turn_from_react(content)


def _complete_cloud_text(messages: list[dict[str, Any]]) -> ModelTurn:
    from backend.agent.models import get_chat_model

    llm = get_chat_model()
    response = llm.invoke(_to_langchain_messages(messages))
    content = _lc_content(response)
    return turn_from_react(content)


def _complete_json_tools(messages: list[dict[str, Any]]) -> ModelTurn:
    from backend.agent.models import get_chat_model
    from backend.mcp.mcp_server import openai_tool_schemas

    llm = get_chat_model().bind_tools(openai_tool_schemas())
    response = llm.invoke(_to_langchain_messages(messages))
    content = _lc_content(response)
    tool_calls = _lc_tool_calls(response)
    if tool_calls:
        return turn_from_tool_calls(tool_calls, content)
    return turn_from_react(content) if _looks_like_react(content) else turn_from_tool_calls(
        [], content
    )


def _looks_like_react(text: str) -> bool:
    body = text or ""
    return bool(re.search(r"^\s*(Action|Final Answer|Thought):", body, re.MULTILINE | re.IGNORECASE))


def _lc_content(response: Any) -> str:
    content = getattr(response, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") == "text":
                parts.append(str(item.get("text") or ""))
        return "".join(parts)
    return str(content or "")


def _lc_tool_calls(response: Any) -> list[dict[str, Any]]:
    raw_calls = getattr(response, "tool_calls", None) or []
    out: list[dict[str, Any]] = []
    for call in raw_calls:
        if isinstance(call, dict):
            out.append(
                {
                    "name": call.get("name") or "",
                    "args": call.get("args") if isinstance(call.get("args"), dict) else {},
                    "id": call.get("id") or "",
                }
            )
            continue
        out.append(
            {
                "name": getattr(call, "name", "") or "",
                "args": getattr(call, "args", None) or {},
                "id": getattr(call, "id", "") or "",
            }
        )
    return out


def _to_langchain_messages(messages: list[dict[str, Any]]):
    from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

    converted = []
    for message in messages:
        role = message.get("role") or "user"
        content = message.get("content") or ""
        if role == "system":
            converted.append(SystemMessage(content=str(content)))
        elif role == "tool":
            converted.append(
                ToolMessage(
                    content=str(content),
                    tool_call_id=str(message.get("tool_call_id") or "call"),
                    name=str(message.get("name") or "tool"),
                )
            )
        elif role == "assistant":
            tool_calls = message.get("tool_calls") or []
            if tool_calls:
                converted.append(
                    AIMessage(
                        content=str(content),
                        tool_calls=[
                            {
                                "name": call.get("name") or "",
                                "args": call.get("args") or {},
                                "id": call.get("id") or f"call_{i}",
                                "type": "tool_call",
                            }
                            for i, call in enumerate(tool_calls)
                        ],
                    )
                )
            else:
                converted.append(AIMessage(content=str(content)))
        else:
            converted.append(HumanMessage(content=str(content)))
    return converted
