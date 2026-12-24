"""
How to talk to the currently selected model.

Cloud chat models get native JSON tools. Local / unknown models get
plain-text ReAct so a 1.7B Ollama model is not asked to emit function calls.

Capability tiers change autonomy (steps, context, invoke style), never
whether recipes or answer validators run. Images, shop, weather, live
facts, and identity always intercept above complete() for every profile.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from backend.agent import config, provider_state

JSON_TOOL_PROVIDERS = frozenset({"openai", "anthropic", "gemini", "groq"})

# Qwen3 (and some Qwen2.5) burns the whole reply on hidden thinking unless
# Ollama is told to turn that off.
_THINK_NAME_MARKERS = ("qwen3", "qwen2.5", "qwen2.5vl", "qwq")

_PARAM_BILLIONS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*[bB]\b")


@dataclass(frozen=True)
class ModelProfile:
    """Bucket for the active model — not a catalogue of every model on earth."""

    style: str  # "text_react" | "json_tools"
    tier: str  # "strict" | "guided" | "autonomous"
    disable_think: bool
    cap_snapshot: bool
    max_tool_steps: int
    temperature: float
    num_ctx: int
    num_predict: int


def _name_looks_like_thinker(model: str) -> bool:
    lowered = (model or "").lower()
    return any(marker in lowered for marker in _THINK_NAME_MARKERS)


def _param_billions(model: str) -> float | None:
    match = _PARAM_BILLIONS_RE.search(model or "")
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def _ollama_tier(model: str) -> str:
    size = _param_billions(model)
    if size is None:
        return "strict"
    if size >= 7:
        return "guided"
    return "strict"


def get_model_profile(
    provider: Optional[str] = None,
    model: Optional[str] = None,
) -> ModelProfile:
    """Return the harness style for a provider/model pair (or the live selection)."""
    if provider is None:
        provider = provider_state.ACTIVE_PROVIDER
    if model is None:
        model = provider_state.get_active_model() or ""

    provider = (provider or "").strip().lower()
    model = model or ""

    if provider in JSON_TOOL_PROVIDERS:
        return ModelProfile(
            style="json_tools",
            tier="autonomous",
            disable_think=False,
            cap_snapshot=False,
            max_tool_steps=max(config.MAX_TOOL_STEPS, 20),
            temperature=0.2,
            num_ctx=config.NUM_CTX,
            num_predict=max(config.NUM_PREDICT, 1024),
        )

    tier = _ollama_tier(model)
    if tier == "guided":
        return ModelProfile(
            style="text_react",
            tier="guided",
            disable_think=_name_looks_like_thinker(model),
            cap_snapshot=True,
            max_tool_steps=max(config.MAX_TOOL_STEPS, 16),
            temperature=0.2,
            num_ctx=max(config.NUM_CTX, 16384),
            num_predict=max(config.NUM_PREDICT, 1024),
        )

    return ModelProfile(
        style="text_react",
        tier="strict",
        disable_think=_name_looks_like_thinker(model),
        cap_snapshot=True,
        max_tool_steps=config.MAX_TOOL_STEPS,
        temperature=config.TEMPERATURE,
        num_ctx=config.NUM_CTX,
        num_predict=config.NUM_PREDICT,
    )
