"""
Which provider/model the app currently talks to, and any API keys pasted
in for cloud providers. Plain module-level state, memory-only: nothing
here is ever written to disk or logged, and the /provider route never
echoes a key back.

The list of providers lives in backend/llm/providers.py.
"""

from backend.agent import config
from backend.llm.providers import CLOUD_PROVIDERS, PROVIDERS

KNOWN_PROVIDERS = list(PROVIDERS)
DEFAULT_MODELS = {name: (spec.get("default_model") or None) for name, spec in PROVIDERS.items()}

ACTIVE_PROVIDER = "ollama"
ACTIVE_MODEL = None
API_KEYS = {}  # provider name -> key, memory-only


def get_active_model() -> str:
    if ACTIVE_MODEL:
        return ACTIVE_MODEL
    if ACTIVE_PROVIDER == "ollama":
        return config.MODEL
    return DEFAULT_MODELS.get(ACTIVE_PROVIDER) or ""


def set_provider(provider: str, model: str = None, api_key: str = None) -> None:
    global ACTIVE_PROVIDER, ACTIVE_MODEL
    ACTIVE_PROVIDER = provider
    if api_key:
        API_KEYS[provider] = api_key
    ACTIVE_MODEL = model or DEFAULT_MODELS.get(provider)
