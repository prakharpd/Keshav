"""
DesktopAgent — one harness loop for every model.

Parse Intent → recipe or Think → Call MCP Tool → Receive Result → Validate → Answer

The model only picks a next step. Recipes, MCP tools, and validators own
truth. LangGraph is not on the live path.
"""

from __future__ import annotations

from typing import Any, Iterator

from backend.agent import config
from backend.agent.browse_targets import (
    bing_search_url,
    product_query,
    search_failed,
    shop_search_url,
    site_name_from_url,
)
from backend.agent.context import history_messages, live_info_hint, soul_text
from backend.agent.image_reply import finish_answer
from backend.agent.llm_client import complete
from backend.agent.model_profile import get_model_profile
from backend.agent.need_web import classify_need
from backend.agent.prompts import build_system_prompt
from backend.agent.recipes import match_recipe
from backend.agent.shop_reply import (
    build_shop_reply,
    listings_from_observations,
    reply_uses_observed_prices,
)
from backend.mcp.guard import needs_approval
from backend.mcp.mcp_server import dispatch
from backend.tools.browser_page_helpers import excerpt_relevant, page_excerpt
from backend.tools.browser_tool import browser_frame_event

_FALLBACK = (
    "I wasn't able to finish that after several tool steps — "
    "could you rephrase or narrow the request?"
)

_CONTINUE = (
    "Continue. Use one tool, or write Final Answer using only the tool results above."
)

_CHAT_NO_BROWSE = frozenset(
    {
        "web_search",
        "open_page",
        "fetch_url",
        "snapshot_page",
        "click_element",
        "read_page",
        "list_links",
        "download_item",
        "close_browser",
    }
)
_STAY_IN_CHAT = (
    "Do not browse. This is a chat question. "
    "Final Answer as Keshav, the local desktop assistant."
)


def _truncate(text: str, limit: int | None = None) -> str:
    limit = limit or config.TOOL_RESULT_LIMIT
    text = text or ""
    if len(text) <= limit:
        return text
    return text[:limit] + "\n… truncated"


def _append_observation(
    messages: list[dict[str, Any]],
    *,
    raw: str,
    name: str,
    args: dict[str, Any],
    result: str,
    style: str,
    tool_call_id: str = "",
) -> list[dict[str, Any]]:
    result_text = _truncate(result)
    if style == "json_tools":
        call_id = tool_call_id or f"call_{name}"
        return messages + [
            {
                "role": "assistant",
                "content": raw or "",
                "tool_calls": [{"name": name, "args": args or {}, "id": call_id}],
            },
            {
                "role": "tool",
                "name": name,
                "content": result_text,
                "tool_call_id": call_id,
            },
        ]
    return messages + [
        {"role": "assistant", "content": raw},
        {
            "role": "user",
            "content": f"Observation ({name}):\n{result_text}\n\n{_CONTINUE}",
        },
    ]


class DesktopAgent:
    """One in-process agent. HITL pauses are stored on this instance."""

    def __init__(self) -> None:
        self._pending: dict[str, Any] | None = None

    def has_pending(self) -> bool:
        return self._pending is not None

    def cancel_pending(self) -> None:
        self._pending = None

    def run(self, user_message: str) -> Iterator[dict[str, Any]]:
        self._pending = None
        recipe = match_recipe(user_message)
        if recipe:
            yield from recipe(user_message)
            return

        gate = classify_need(user_message)
        profile = get_model_profile()
        extra = []
        soul = soul_text()
        if soul:
            extra.append("Agent identity:\n" + soul)
        hint = live_info_hint(user_message)
        if hint:
            extra.append(hint)
        system = build_system_prompt(
            needs_images=False,
            extra="\n\n".join(extra),
            style=profile.style,
        )
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system},
            *history_messages(),
        ]
        yield from self._loop(
            messages,
            used_tools=[],
            needs_browse=(gate.action == "browse"),
            user_message=user_message,
            last_result="",
            observations=[],
        )

    def resume(self, approved: bool) -> Iterator[dict[str, Any]]:
        pending = self._pending
        self._pending = None
        if not pending:
            yield {"type": "error", "text": "Nothing is waiting for approval."}
            yield {"type": "done"}
            return
        if not approved:
            text = finish_answer("Okay, I did not run that command.")
            yield {"type": "answer", "text": text}
            yield {"type": "done"}
            return
        name, args = pending["name"], pending["args"]
        yield {"type": "tool_call", "name": name, "args": args}
        result = dispatch(name, args, approved=True)
        yield {"type": "tool_result", "name": name, "result": _truncate(result, 800)}
        frame = browser_frame_event(name)
        if frame:
            yield frame
        profile = get_model_profile()
        messages = _append_observation(
            pending["messages"],
            raw=pending.get("raw") or "",
            name=name,
            args=args,
            result=result,
            style=profile.style,
            tool_call_id=pending.get("tool_call_id") or "",
        )
        used = list(pending["used_tools"]) + [name]
        yield from self._loop(
            messages,
            used_tools=used,
            needs_browse=bool(pending.get("needs_browse")),
            user_message=pending.get("user_message") or "",
            last_result=result,
            observations=list(pending.get("observations") or []) + [(name, result)],
        )

    def _loop(
        self,
        messages: list[dict[str, Any]],
        used_tools: list[str],
        *,
        needs_browse: bool = False,
        user_message: str = "",
        last_result: str = "",
        observations: list[tuple[str, str]] | None = None,
    ) -> Iterator[dict[str, Any]]:
        observations = list(observations or [])
        profile = get_model_profile()
        for _step in range(profile.max_tool_steps):
            try:
                turn = complete(messages)
            except Exception as exc:
                yield {"type": "error", "text": f"Model request failed: {exc}"}
                yield {"type": "done"}
                return

            raw = turn.raw
            step = turn.step
            thought = (step.get("thought") or "").strip()
            if thought:
                yield {"type": "thought", "text": thought}

            forced = _maybe_force_tool(
                used_tools,
                step,
                needs_browse=needs_browse,
                user_message=user_message,
                last_result=last_result,
            )
            if forced:
                step = {
                    "kind": "tool",
                    "name": forced[0],
                    "args": forced[1],
                    "thought": thought,
                }
                yield {
                    "type": "thought",
                    "text": f"Need {forced[0]} before answering.",
                }

            if step["kind"] == "final":
                text = _user_facing_reply(
                    step.get("text") or "",
                    observations,
                    user_message=user_message,
                )
                text = finish_answer(text)
                yield {"type": "answer", "text": text}
                yield {"type": "done"}
                return

            if step["kind"] != "tool":
                text = (step.get("text") or "").strip()
                if text:
                    text = finish_answer(
                        _user_facing_reply(text, observations, user_message=user_message)
                    )
                    yield {"type": "answer", "text": text}
                    yield {"type": "done"}
                    return
                messages.append({"role": "assistant", "content": raw or ""})
                hint = (
                    "Call a tool or answer the user using only the tool results above."
                    if profile.style == "json_tools"
                    else "Reply with Action + Action Input, or Final Answer."
                )
                messages.append({"role": "user", "content": hint})
                continue

            name = step["name"]
            args = step.get("args") or {}
            if not needs_browse and name in _CHAT_NO_BROWSE:
                messages = _append_observation(
                    messages,
                    raw=raw,
                    name=name,
                    args=args,
                    result=_STAY_IN_CHAT,
                    style=profile.style,
                    tool_call_id=turn.tool_call_id,
                )
                continue
            reason = needs_approval(name, args)
            if reason:
                self._pending = {
                    "messages": messages,
                    "name": name,
                    "args": args,
                    "raw": raw,
                    "used_tools": used_tools,
                    "needs_browse": needs_browse,
                    "user_message": user_message,
                    "observations": observations,
                    "tool_call_id": turn.tool_call_id,
                }
                yield {
                    "type": "approval_needed",
                    "name": name,
                    "args": args,
                    "reason": reason,
                }
                yield {"type": "done"}
                return

            yield {"type": "tool_call", "name": name, "args": args}
            result = dispatch(name, args, approved=True)
            last_result = result
            observations.append((name, result))
            yield {"type": "tool_result", "name": name, "result": _truncate(result, 800)}
            frame = browser_frame_event(name)
            if frame:
                yield frame
            used_tools = used_tools + [name]
            messages = _append_observation(
                messages,
                raw=raw,
                name=name,
                args=args,
                result=result,
                style=profile.style,
                tool_call_id=turn.tool_call_id,
            )

        text = finish_answer(_FALLBACK)
        yield {"type": "answer", "text": text}
        yield {"type": "done"}


def _user_facing_reply(
    model_text: str,
    observations: list[tuple[str, str]],
    *,
    user_message: str = "",
) -> str:
    """Prefer real listings / page text over a model paraphrase."""
    listings = listings_from_observations(observations)
    if listings:
        if reply_uses_observed_prices(model_text, listings):
            return (model_text or "").strip()
        store = site_name_from_url(listings[0].get("url") or "")
        return build_shop_reply(product_query(user_message), listings, store=store)

    page_obs = [text for name, text in observations if name in {"read_page", "list_links"}]
    excerpt = page_excerpt(page_obs)
    if excerpt and excerpt_relevant(excerpt, user_message):
        return excerpt
    if page_obs:
        return "I opened a page but it did not match that question. Try asking again."
    text = (model_text or "").strip()
    if search_failed(text) or "parseable" in text.lower():
        page_bits = [t for n, t in observations if n in {"web_search", "open_page"}]
        if page_bits and not search_failed(page_bits[-1]):
            return page_bits[-1][:1500]
        return "I could not read live listings for that. Try asking again."
    return text or _FALLBACK


def _maybe_force_tool(
    used: list[str],
    step: dict[str, Any],
    *,
    needs_browse: bool = False,
    user_message: str = "",
    last_result: str = "",
) -> tuple[str, dict[str, Any]] | None:
    """Small models often Final-Answer with no tools. Make them search or read."""
    shop = shop_search_url(user_message)

    if needs_browse and "open_page" not in used:
        if "web_search" in used and search_failed(last_result):
            return "open_page", {"url": shop or bing_search_url(user_message)}
        if not used:
            if shop:
                return "open_page", {"url": shop}
            if step.get("kind") == "tool":
                return None
            query = (user_message or "latest news").strip()[:80]
            return "web_search", {"query": query}

    if shop and "open_page" in used and "snapshot_page" not in used and "read_page" not in used:
        return "read_page", {}

    if "open_page" in used and not any(name in used for name in ("read_page", "list_links")):
        if step.get("kind") == "final" or (
            step.get("kind") == "tool" and step.get("name") == "close_browser"
        ):
            return "read_page", {}
    return None
