"""Model adapters. Use get_llm() to get whichever model the UI selected."""

from backend.llm.base import LLM, LLMError
from backend.llm.think import parse_json, strip_think
from backend.llm.profile import Profile, get_profile
from backend.llm.registry import active_profile, get_llm

__all__ = [
    "LLM",
    "LLMError",
    "Profile",
    "active_profile",
    "get_llm",
    "get_profile",
    "parse_json",
    "strip_think",
]
