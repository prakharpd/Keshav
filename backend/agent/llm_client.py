"""
Dispatches to whichever provider is currently active (see
backend/agent/provider_state.py) — Ollama by default, or a cloud
provider once someone switches via POST /provider. Nothing else in the
app (agent_loop.py, research_tool.py) needs to know which one is in use.
"""

from backend.agent import provider_state
from backend.agent.providers.registry import PROVIDERS


def _active_provider_and_key():
    provider = PROVIDERS[provider_state.ACTIVE_PROVIDER]
    api_key = provider_state.API_KEYS.get(provider_state.ACTIVE_PROVIDER)
    return provider, api_key


def call_llm(messages):
    """One request to whichever model is active, with tools attached."""
    provider, api_key = _active_provider_and_key()
    return provider.call_llm(messages, model=provider_state.get_active_model(), api_key=api_key)


def ask_llm_plain(prompt: str) -> str:
    """A plain, tool-free LLM call used by research mode's planning and report writing steps."""
    provider, api_key = _active_provider_and_key()
    return provider.ask_llm_plain(prompt, model=provider_state.get_active_model(), api_key=api_key)


def ask_llm_verify(prompt: str) -> str:
    """A second LLM call used only for research mode's verify steps. Kept
    as a separate function from ask_llm_plain because it does a different
    job (judging a source, not writing prose) — but it uses the same
    model/provider as everything else in the app."""
    return ask_llm_plain(prompt)
