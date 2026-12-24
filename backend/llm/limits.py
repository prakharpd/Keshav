"""
How much the harness asks of the current model.

The same loop runs for every model. Only these numbers change. Small models
get short lists, little text and more help from code. Big models get more
room and more freedom. Set MODEL_TIER in .env to force one.
"""

import os
import re
from dataclasses import dataclass, replace

SIZE_IN_NAME = re.compile(r"(\d+(?:\.\d+)?)\s*([bm])\b", re.IGNORECASE)
SMALL_UNDER = 4  # billions of parameters
MEDIUM_UNDER = 16
LOCAL = ("ollama", "lmstudio", "custom")


@dataclass(frozen=True)
class Limits:
    tier: str
    num_ctx: int  # context window asked from Ollama
    answer_tokens: int
    evidence_chars: int  # page text that goes into one prompt
    pages: int  # pages read for one search
    history_turns: int
    max_steps: int
    questions: int  # sub-questions in research


TIERS = {
    "small": Limits("small", 8192, 700, 5000, 3, 4, 4, 3),
    "medium": Limits("medium", 8192, 1200, 9000, 4, 6, 6, 4),
    "large": Limits("large", 16384, 3000, 30000, 5, 12, 10, 5),
}


def billions(text):
    """"2.0B" -> 2.0, "751.63M" -> 0.75, "qwen3:1.7b" -> 1.7, no size -> None."""
    found = SIZE_IN_NAME.search(text or "")
    if not found:
        return None
    number = float(found.group(1))
    return number / 1000 if found.group(2).lower() == "m" else number


def tier_for(provider, model, info):
    forced = os.environ.get("MODEL_TIER", "").strip().lower()
    if forced in TIERS:
        return forced
    local = provider in LOCAL and "cloud" not in model
    size = info.get("billions") or billions(model)
    if size is None:
        return "small" if local else "large"
    if size < SMALL_UNDER:
        return "small"
    return "medium" if size < MEDIUM_UNDER else "large"


def limits_for(provider, model, info):
    limits = TIERS[tier_for(provider, model, info)]
    context = info.get("context") or 0
    if context and context < limits.num_ctx:  # some models have a short memory
        return replace(limits, num_ctx=context, evidence_chars=min(limits.evidence_chars, context))
    return limits
