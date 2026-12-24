"""
Memory & context manager.

Conversation history stays in conversation_memory. This module adds the
workspace identity file (SOUL.md) and a short live-info hint so the 1.7B
model does not have to vote in JSON about whether to use tools.
"""

from __future__ import annotations

from backend.agent import config
from backend.agent.browse_targets import product_query, shop_search_url
from backend.agent.need_web import classify_need
from backend.memory.conversation_memory import get_history


def soul_text() -> str:
    path = config.SOUL_PATH
    try:
        if path.is_file():
            return path.read_text(encoding="utf-8", errors="replace")[:1500]
    except OSError:
        pass
    return ""


def live_info_hint(user_message: str) -> str:
    gate = classify_need(user_message)
    if gate.needs_images:
        return (
            "The user wants a picture. Use open_page on Bing Images, snapshot_page, "
            "click_element, then download_item. Never invent a filename."
        )
    shop = shop_search_url(user_message)
    if shop:
        query = product_query(user_message)
        return (
            f"Shop request. The search query is only {query!r} on the named store. "
            "Do not type the full sentence into search. Skip ads. Quote real ₹ prices."
        )
    if gate.action == "browse":
        return (
            "This needs live information. Use web_search or fetch_url (or open_page "
            "if you must click). Do not invent headlines, prices, or URLs. Skip ads."
        )
    return (
        "Stay in chat. Do not call web_search or open_page. "
        "Answer from general knowledge. Do not say you lack access or live data. "
        "If they asked who you are, you are Keshav, a local desktop assistant."
    )


def history_messages() -> list[dict[str, str]]:
    messages = []
    for entry in get_history():
        role = entry.get("role")
        content = entry.get("content") or ""
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    return messages
