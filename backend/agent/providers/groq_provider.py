"""Groq's API is OpenAI-compatible — same request/response shape, different
host and model catalog. See openai_compatible.py for the shared logic."""

from backend.agent.providers import openai_compatible

BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_MODEL = "openai/gpt-oss-20b"


def call_llm(messages, model: str, api_key: str):
    return openai_compatible.call_llm(BASE_URL, messages, model, api_key)


def ask_llm_plain(prompt: str, model: str, api_key: str) -> str:
    return openai_compatible.ask_llm_plain(BASE_URL, prompt, model, api_key)
