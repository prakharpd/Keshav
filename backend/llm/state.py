"""Which provider and model are in use. Keys pasted in the page stay in memory only."""

from backend import config
from backend.llm.providers import PROVIDERS

current = {"provider": "ollama", "model": ""}
api_keys = {}  # provider name -> key


def model_name():
    if current["model"]:
        return current["model"]
    if current["provider"] == "ollama":
        return config.MODEL
    return PROVIDERS.get(current["provider"], {}).get("default_model") or ""


def set_provider(provider, model="", api_key=""):
    if api_key:
        api_keys[provider] = api_key
    current["provider"] = provider
    current["model"] = model or ""
