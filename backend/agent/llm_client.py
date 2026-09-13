"""
The actual HTTP calls to Ollama. Nothing in here knows about the agent
loop or conversation history — just "send these messages, get a reply".
"""

import requests

from backend.agent.config import API_URL, MODEL
from backend.tools.registry import TOOLS


def call_ollama(messages):
    """One request to Ollama's /api/chat, with tools attached."""
    response = requests.post(
        API_URL,
        json={
            "model": MODEL,
            "messages": messages,
            "tools": TOOLS,
            "stream": False,  # get one full reply back instead of a token stream
        },
        timeout=120,  # local models + browser actions can take a while
    )
    response.raise_for_status()
    return response.json()["message"]


def ask_llm_plain(prompt: str) -> str:
    """A plain, tool-free LLM call used by research mode's planning and report writing steps."""
    response = requests.post(
        API_URL,
        json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        },
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["message"]["content"]


def ask_llm_verify(prompt: str) -> str:
    """A second LLM call used only for research mode's verify steps. Kept
    as a separate function from ask_llm_plain because it does a different
    job (judging a source, not writing prose) — but it uses the same
    model as everything else in the app."""
    response = requests.post(
        API_URL,
        json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        },
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["message"]["content"]
