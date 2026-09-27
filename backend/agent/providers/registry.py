"""
Every LLM provider the app can talk to, keyed by the name used in
provider_state.py and the /provider route. llm_client.py picks one of
these at request time based on whichever is currently active.
"""

from backend.agent.providers import (
    anthropic_provider,
    gemini_provider,
    groq_provider,
    ollama_provider,
    openai_provider,
)

PROVIDERS = {
    "ollama": ollama_provider,
    "openai": openai_provider,
    "groq": groq_provider,
    "gemini": gemini_provider,
    "anthropic": anthropic_provider,
}
