"""
The providers the app knows about. Only data.

kind: ollama (local server), openai (anything with the OpenAI chat API),
anthropic or gemini. needs_key False means a key is optional.
An empty default_model means the person must type one.
"""

import os

from dotenv import load_dotenv

load_dotenv()


def entry(kind, base_url="", needs_key=True, default_model=""):
    return {"kind": kind, "base_url": base_url, "needs_key": needs_key, "default_model": default_model}


PROVIDERS = {
    "ollama": entry("ollama", needs_key=False),
    "openai": entry("openai", "https://api.openai.com/v1", default_model="gpt-5-mini"),
    "anthropic": entry("anthropic", os.environ.get("ANTHROPIC_BASE_URL", ""), default_model="claude-haiku-5-5"),
    "gemini": entry("gemini", default_model="gemini-3.5-flash"),
    "groq": entry("openai", "https://api.groq.com/openai/v1", default_model="openai/gpt-oss-20b"),
    "openrouter": entry("openai", "https://openrouter.ai/api/v1", default_model="openai/gpt-oss-20b"),
    "huggingface": entry("openai", "https://router.huggingface.co/v1", default_model="openai/gpt-oss-20b"),
    "together": entry("openai", "https://api.together.xyz/v1"),
    "mistral": entry("openai", "https://api.mistral.ai/v1", default_model="mistral-small-latest"),
    "deepseek": entry("openai", "https://api.deepseek.com/v1", default_model="deepseek-chat"),
    "lmstudio": entry("openai", "http://localhost:1234/v1", needs_key=False),
    # your own server: CUSTOM_LLM_BASE_URL (for example http://localhost:8000/v1) in .env
    "custom": entry("openai", os.environ.get("CUSTOM_LLM_BASE_URL", ""), needs_key=False,
                    default_model=os.environ.get("CUSTOM_LLM_MODEL", "")),
}

CLOUD_PROVIDERS = [name for name in PROVIDERS if name != "ollama"]
