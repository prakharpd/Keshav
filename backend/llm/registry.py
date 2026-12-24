"""Builds the model object for whatever is selected in the page right now."""

from backend import config
from backend.llm import state
from backend.llm.anthropic import AnthropicLLM
from backend.llm.gemini import GeminiLLM
from backend.llm.http import LLMError
from backend.llm.ollama import OllamaLLM
from backend.llm.openai import OpenAILLM
from backend.llm.providers import PROVIDERS

KINDS = {"ollama": OllamaLLM, "openai": OpenAILLM, "anthropic": AnthropicLLM, "gemini": GeminiLLM}
made = {}  # reused, so each model is only asked about itself once


def get_llm():
    provider = state.current["provider"]
    spec = PROVIDERS.get(provider)
    if spec is None:
        raise LLMError(f"Unknown provider '{provider}'.")
    model = state.model_name()
    if not model:
        raise LLMError(f"No model chosen for {provider}. Pick one in the model menu.")
    key = state.api_keys.get(provider, "")
    if spec["needs_key"] and not key:
        raise LLMError(f"No API key set for {provider}. Add it in the model menu.")
    base = config.OLLAMA_HOST if spec["kind"] == "ollama" else spec.get("base_url", "")
    if spec["kind"] == "openai" and not base:
        raise LLMError(f"{provider} needs a server address (CUSTOM_LLM_BASE_URL in .env).")
    wanted = (provider, model, key, base)
    if wanted not in made:
        made[wanted] = KINDS[spec["kind"]](provider, model, key, base)
    return made[wanted]
