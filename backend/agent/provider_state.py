"""
Which provider/model the app currently talks to, and any API keys pasted
in for cloud providers. Plain module-level state, memory-only — mirrors
how backend/memory/conversation_memory.py already keeps this single-user
app's state in a global. Nothing here is ever written to disk or logged;
the /provider route in backend/flask_app/app.py never echoes a key back.
"""

from backend.agent import config

CLOUD_PROVIDERS = ["openai", "groq", "gemini", "anthropic"]
KNOWN_PROVIDERS = ["ollama"] + CLOUD_PROVIDERS

DEFAULT_MODELS = {
    "ollama": None,  # falls back to config.MODEL (the .env default)
    "openai": "gpt-5-mini",
    "groq": "openai/gpt-oss-20b",
    "gemini": "gemini-3.5-flash",
    "anthropic": "claude-haiku-4-5",
}

ACTIVE_PROVIDER = "ollama"
ACTIVE_MODEL = None
API_KEYS = {}  # provider name -> key, memory-only


def get_active_model() -> str:
    return ACTIVE_MODEL or DEFAULT_MODELS.get(ACTIVE_PROVIDER) or config.MODEL


def set_provider(provider: str, model: str = None, api_key: str = None) -> None:
    global ACTIVE_PROVIDER, ACTIVE_MODEL
    ACTIVE_PROVIDER = provider
    if api_key:
        API_KEYS[provider] = api_key
    ACTIVE_MODEL = model or DEFAULT_MODELS.get(provider)
