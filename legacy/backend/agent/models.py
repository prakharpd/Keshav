"""
Build a LangChain chat model object for whichever provider the UI last
selected. The rest of the app still learns the active provider from
provider_state.py; this module is only the LangChain-facing factory so
new graph/agent code does not re-implement the same if/elif table.

LangChain expects ready-made chat model objects (with .invoke / .bind_tools),
not raw HTTP like llm_client.py's provider registry. Call get_chat_model()
whenever you need a fresh instance tied to the current in-memory selection —
we do not cache instances on this module because ACTIVE_PROVIDER and API_KEYS
can change between requests on a long-running Flask process.

Import the vendor chat classes lazily at module top (not inside branches) so
import errors surface immediately when requirements.txt is missing a package,
instead of halfway through the first request for that provider.
"""

from langchain_anthropic import ChatAnthropic
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

from backend.agent import config
from backend.agent import provider_state
from backend.agent.model_profile import get_model_profile


def get_chat_model():
    """Return a LangChain chat model for whichever provider is active right now."""
    provider = provider_state.ACTIVE_PROVIDER
    model = provider_state.get_active_model()
    profile = get_model_profile(provider, model)

    # get_active_model() already merges ACTIVE_MODEL, per-provider defaults, and
    # config.MODEL for Ollama — we do not duplicate that logic here on purpose.

    # ------------------------------------------------------------------
    # Local Ollama
    # ------------------------------------------------------------------
    # Ollama runs as a separate daemon on a host:port, not a vendor cloud.
    # LangChain's ChatOllama talks to that HTTP endpoint directly, so we pass
    # config.OLLAMA_HOST (same value llm_client already uses) instead of an
    # api_key. The model string is whatever get_active_model() resolved —
    # usually config.MODEL from .env when the user never picked a cloud model.
    if provider == "ollama":
        # reasoning=False maps to Ollama think:false so Qwen3 does not
        # spend the whole token budget on hidden thinking.
        kwargs = {
            "model": model,
            "base_url": config.OLLAMA_HOST,
            "temperature": profile.temperature,
        }
        if profile.disable_think:
            kwargs["reasoning"] = False
        return ChatOllama(**kwargs)

    # ------------------------------------------------------------------
    # Hosted APIs (keys from POST /provider, memory-only)
    # ------------------------------------------------------------------
    # For every cloud provider we read the key once here. provider_state never
    # persists keys to disk; if the user has not pasted a key yet, we still
    # construct the client and let the SDK fail on the first call with a clear
    # auth error rather than inventing a default key or blocking import time.
    api_key = provider_state.API_KEYS.get(provider)

    # OpenAI: default stack in many LangChain tutorials; same api_key kwarg as
    # the official openai package expects when you construct a client yourself.
    if provider == "openai":
        return ChatOpenAI(
            model=model,
            api_key=api_key,
            temperature=profile.temperature,
        )

    # Groq serves OpenAI-compatible chat models on their own infra — LangChain
    # wraps groq's client; model names in provider_state (e.g. openai/gpt-oss-20b)
    # are passed through unchanged because Groq's API expects those slugs.
    if provider == "groq":
        return ChatGroq(
            model=model,
            api_key=api_key,
            temperature=profile.temperature,
        )

    # Gemini is stored as provider name "gemini" in provider_state, but the
    # LangChain integration class is ChatGoogleGenerativeAI and the keyword for
    # the key is google_api_key, not api_key — easy to get wrong when copying
    # from the OpenAI branch above.
    if provider == "gemini":
        return ChatGoogleGenerativeAI(
            model=model,
            google_api_key=api_key,
            temperature=profile.temperature,
        )

    # Anthropic uses the same api_key pattern as OpenAI/Groq; model IDs follow
    # Anthropic's claude-* naming that DEFAULT_MODELS already encodes.
    if provider == "anthropic":
        return ChatAnthropic(
            model=model,
            api_key=api_key,
            temperature=profile.temperature,
        )

    # ------------------------------------------------------------------
    # Guard rail
    # ------------------------------------------------------------------
    # set_provider() only accepts KNOWN_PROVIDERS today, so normal runtime
    # paths should never land here. If they do, something called us with a
    # corrupted ACTIVE_PROVIDER — better a loud ValueError at the factory than
    # None leaking into LangGraph and exploding ten frames later.
    raise ValueError(f"Unknown active provider: {provider!r}")