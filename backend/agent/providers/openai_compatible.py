"""
Shared request/response logic for any provider that speaks OpenAI's
chat/completions dialect. OpenAI and Groq both do — only the base URL
and default model differ between them, so openai_provider.py and
groq_provider.py are thin wrappers that just call into this module.
"""

import requests

from backend.tools.registry import TOOLS


def call_llm(base_url: str, messages, model: str, api_key: str):
    """registry.py's TOOLS list is already in this dialect's exact shape —
    no conversion needed, unlike Anthropic/Gemini."""
    response = requests.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": messages, "tools": TOOLS},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]


def ask_llm_plain(base_url: str, prompt: str, model: str, api_key: str) -> str:
    response = requests.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={"model": model, "messages": [{"role": "user", "content": prompt}]},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]
