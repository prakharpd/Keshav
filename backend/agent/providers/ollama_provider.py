"""
The actual HTTP calls to Ollama. Moved here from the old llm_client.py
almost unchanged — llm_client.py is now just a dispatcher that picks
whichever provider module is active.
"""

import uuid

import requests

from backend.agent import config
from backend.tools.registry import TOOLS


def call_llm(messages, model, api_key=None):
    """One request to Ollama's /api/chat, with tools attached.

    api_key is accepted but unused — Ollama needs none — so every
    provider module shares the same call signature.
    """
    response = requests.post(
        config.API_URL,
        json={
            "model": model,
            "messages": messages,
            "tools": TOOLS,
            "stream": False,  # get one full reply back instead of a token stream
        },
        timeout=120,  # local models + browser actions can take a while
    )
    response.raise_for_status()
    message = response.json()["message"]
    _synthesize_tool_call_ids(message)
    return message


def ask_llm_plain(prompt: str, model: str, api_key=None) -> str:
    """A plain, tool-free LLM call used by research mode's planning and report writing steps."""
    response = requests.post(
        config.API_URL,
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        },
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["message"]["content"]


def _synthesize_tool_call_ids(message):
    """Ollama's /api/chat never puts an id on a tool call. Every cloud
    provider does, and needs one echoed back on the matching tool result
    to know which call it answers — so give each Ollama call a stable one
    too, letting agent_loop.py treat every provider identically."""
    for call in message.get("tool_calls") or []:
        call.setdefault("id", f"call_{uuid.uuid4().hex[:12]}")
