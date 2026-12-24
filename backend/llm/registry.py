"""Build the right LLM object for the provider/model currently selected in the UI."""

from __future__ import annotations

from backend.agent import provider_state
from backend.llm.anthropic_api import AnthropicLLM
from backend.llm.base import LLM, LLMError
from backend.llm.gemini_api import GeminiLLM
from backend.llm.ollama_api import OllamaLLM
from backend.llm.openai_compat import OpenAICompatLLM
from backend.llm.profile import Profile, get_profile
from backend.llm.providers import PROVIDERS

_KINDS = {
    "ollama": OllamaLLM,
    "openai": OpenAICompatLLM,
    "anthropic": AnthropicLLM,
    "gemini": GeminiLLM,
}


def active_profile() -> Profile:
    return get_profile(provider_state.ACTIVE_PROVIDER, provider_state.get_active_model())


def get_llm(provider: str | None = None, model: str | None = None) -> LLM:
    """The model to use right now. Nothing is cached: the UI can switch at any time."""
    from backend.agent import config

    provider = (provider or provider_state.ACTIVE_PROVIDER or "ollama").lower()
    spec = PROVIDERS.get(provider)
    if spec is None:
        raise LLMError(f"Unknown provider '{provider}'.")
    model = model or provider_state.get_active_model()
    if not model:
        raise LLMError(f"No model chosen for {provider}. Pick one in the model menu.")

    api_key = provider_state.API_KEYS.get(provider, "")
    if spec["needs_key"] and not api_key:
        raise LLMError(f"No API key set for {provider}. Add it in the model menu.")

    if spec["kind"] == "ollama":
        base_url = config.OLLAMA_HOST
    else:
        base_url = spec.get("base_url", "")
        if spec["kind"] == "openai" and not base_url:
            raise LLMError(f"{provider} needs a server address (set CUSTOM_LLM_BASE_URL in .env).")

    profile = get_profile(provider, model)
    cls = _KINDS[spec["kind"]]
    llm = cls(model, api_key=api_key, base_url=base_url, num_ctx=profile.num_ctx)
    llm.provider = provider
    return llm
