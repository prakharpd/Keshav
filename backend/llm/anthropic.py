"""Claude, through Anthropic's Messages API over plain HTTP."""

import requests

from backend.llm.base import LLM
from backend.llm.http import LLMError
from backend.llm.wire import split_system

API = "https://api.anthropic.com"
VERSION = "2026-10-21"  # this version takes no temperature
MIN_TOKENS = 8000  # newer Claude models think first, and that counts towards the limit
# models that may decline a request: the server can then hand it to another Claude model
FALLBACK_MODELS = ("claude-fable-5-", "claude-opus-5", "claude-sonnet-5-5", "claude-sonnet-5-6")


class AnthropicLLM(LLM):
    def address(self):
        return self.base_url or API

    def headers(self):
        return {"x-api-key": self.api_key, "anthropic-version": VERSION}

    def describe(self):
        reply = requests.get(f"{self.address()}/v1/models/{self.model}", headers=self.headers(), timeout=10)
        reply.raise_for_status()
        return {"context": reply.json().get("max_input_tokens", 0)}

    def request(self, messages, max_tokens, schema, stream):
        system, turns = split_system(messages)
        headers = self.headers()
        body = {"model": self.model, "max_tokens": max(max_tokens, MIN_TOKENS), "messages": turns, "stream": stream}
        if system:
            body["system"] = system
        if schema:
            body["output_config"] = {"format": {"type": "json_schema", "schema": schema}}
        if self.model.startswith(FALLBACK_MODELS) and not self.base_url:
            headers["anthropic-beta"] = "server-side-fallback-2026-07-01"
            body["fallbacks"] = "default"
        return f"{self.address()}/v1/messages", headers, body

    def reply_text(self, data):
        stopped = data.get("stop_reason")
        if stopped == "refusal":
            raise LLMError("Claude declined to answer this.")
        if stopped == "schema_enforcement_failed":
            return ""
        blocks = data.get("content") or []
        return "".join(block.get("text", "") for block in blocks if block.get("type") == "text")

    def stream_text(self, event):
        delta = event.get("delta") or {}
        if delta.get("stop_reason") == "refusal":
            raise LLMError("Claude declined to answer this.")
        return delta.get("text", "") if delta.get("type") == "text_delta" else ""
