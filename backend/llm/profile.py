"""
How much to ask of the current model.

The same pipelines run for every model. Only these knobs change: how much
text we feed it, how many pages we read, how many tool steps we allow.
A 1.7B model gets short, simple jobs. A big cloud model gets more room.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

_SIZE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*b\b", re.IGNORECASE)


@dataclass(frozen=True)
class Profile:
    tier: str  # "small" | "medium" | "large"
    num_ctx: int  # context window we ask Ollama for
    answer_tokens: int  # max length of a normal answer
    evidence_chars: int  # how much page text goes into one prompt
    max_sources: int  # pages to read for a quick lookup
    max_steps: int  # tool steps in the free-form agent loop
    research_questions: int  # sub-questions in deep research
    research_sources: int  # pages per sub-question in deep research
    research_rounds: int  # extra "fill the gap" rounds


_TIERS = {
    "small": Profile("small", 8192, 600, 3200, 3, 8, 3, 2, 0),
    "medium": Profile("medium", 16384, 900, 6500, 4, 12, 4, 3, 1),
    "large": Profile("large", 32768, 1500, 14000, 5, 16, 5, 3, 2),
}


def model_size_billions(model: str) -> float | None:
    match = _SIZE_RE.search(model or "")
    return float(match.group(1)) if match else None


def detect_tier(provider: str, model: str) -> str:
    forced = os.environ.get("MODEL_TIER", "").strip().lower()
    if forced in _TIERS:
        return forced
    provider = (provider or "").lower()
    name = (model or "").lower()
    if provider not in ("ollama", "lmstudio", "custom"):
        return "large"
    if "cloud" in name:  # Ollama's hosted models
        return "large"
    size = model_size_billions(name)
    if size is None:
        return "small"
    if size >= 14:
        return "large"
    if size >= 7:
        return "medium"
    return "small"


def get_profile(provider: str, model: str) -> Profile:
    return _TIERS[detect_tier(provider, model)]
