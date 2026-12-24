"""Anthropic Messages API (Claude), plain HTTP so no extra package is needed."""

from __future__ import annotations

import requests

from backend.llm.base import LLM, LLMError
from backend.llm.wire import error_text, normalize_messages


class AnthropicLLM(LLM):
    provider = "anthropic"

    def _complete(self, messages, *, temperature, max_tokens, json_schema, stop=None) -> str:
        system, turns = normalize_messages(messages)
        body: dict = {
            "model": self.model,
            "max_tokens": max(int(max_tokens), 64),
            "messages": turns,
            "temperature": temperature,
        }
        if system:
            body["system"] = system
        if stop:
            body["stop_sequences"] = [s for s in stop if s.strip()]
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        url = f"{self.base_url or 'https://api.anthropic.com'}/v1/messages"
        response = None
        for _attempt in range(2):
            try:
                response = requests.post(url, headers=headers, json=body, timeout=self.timeout)
            except requests.ConnectionError as exc:
                raise LLMError(f"Cannot reach Anthropic. ({exc.__class__.__name__})") from exc
            except requests.Timeout as exc:
                raise LLMError("Claude took too long to answer.") from exc
            # Some newer models refuse a custom temperature: drop it and retry once.
            if (
                response.status_code == 400
                and "temperature" in error_text(response).lower()
                and "temperature" in body
            ):
                body.pop("temperature")
                continue
            break
        if response.status_code in (401, 403):
            raise LLMError(f"anthropic: the API key was rejected. ({error_text(response)})")
        if response.status_code == 404:
            raise LLMError(f"anthropic: model '{self.model}' was not found. ({error_text(response)})")
        if response.status_code == 429:
            raise LLMError(f"anthropic: rate limit or quota reached. ({error_text(response)})")
        if not response.ok:
            raise LLMError(f"anthropic error {response.status_code}: {error_text(response)}")
        blocks = response.json().get("content") or []
        return "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
