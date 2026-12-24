"""Model adapters. get_llm() gives whichever model is selected right now."""

from backend.llm.http import LLMError
from backend.llm.registry import get_llm
