"""
The list of providers the app knows about. Pure data, no logic.

kind:
  ollama  - local Ollama server (also its :cloud models)
  openai  - anything that speaks the OpenAI chat API (needs base_url)
  anthropic / gemini - their own APIs
needs_key: False means a key is optional (local servers).
default_model: used when the user does not pick one. "" means the user must type one.
"""

from __future__ import annotations

import os

PROVIDERS: dict[str, dict] = {
    "ollama": {"kind": "ollama", "needs_key": False, "default_model": ""},
    "openai": {
        "kind": "openai",
        "base_url": "https://api.openai.com/v1",
        "needs_key": True,
        "default_model": "gpt-5-mini",
    },
    "groq": {
        "kind": "openai",
        "base_url": "https://api.groq.com/openai/v1",
        "needs_key": True,
        "default_model": "openai/gpt-oss-20b",
    },
    "anthropic": {
        "kind": "anthropic",
        "needs_key": True,
        "default_model": "claude-haiku-5-5",
    },
    "gemini": {
        "kind": "gemini",
        "needs_key": True,
        "default_model": "gemini-3.5-flash",
    },
    "openrouter": {
        "kind": "openai",
        "base_url": "https://openrouter.ai/api/v1",
        "needs_key": True,
        "default_model": "openai/gpt-oss-20b",
    },
    "huggingface": {
        "kind": "openai",
        "base_url": "https://router.huggingface.co/v1",
        "needs_key": True,
        "default_model": "openai/gpt-oss-20b",
    },
    "together": {
        "kind": "openai",
        "base_url": "https://api.together.xyz/v1",
        "needs_key": True,
        "default_model": "",
    },
    "mistral": {
        "kind": "openai",
        "base_url": "https://api.mistral.ai/v1",
        "needs_key": True,
        "default_model": "mistral-small-latest",
    },
    "deepseek": {
        "kind": "openai",
        "base_url": "https://api.deepseek.com/v1",
        "needs_key": True,
        "default_model": "deepseek-chat",
    },
    "lmstudio": {
        "kind": "openai",
        "base_url": "http://localhost:1234/v1",
        "needs_key": False,
        "default_model": "",
    },
    # Your own server: set CUSTOM_LLM_BASE_URL (e.g. http://localhost:8000/v1) in .env.
    "custom": {
        "kind": "openai",
        "base_url": os.environ.get("CUSTOM_LLM_BASE_URL", ""),
        "needs_key": False,
        "default_model": os.environ.get("CUSTOM_LLM_MODEL", ""),
    },
}

LOCAL_PROVIDER = "ollama"
CLOUD_PROVIDERS = [name for name in PROVIDERS if name != LOCAL_PROVIDER]
