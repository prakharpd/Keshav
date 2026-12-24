"""Google Gemini generateContent API, plain HTTP."""

from __future__ import annotations

import requests

from backend.llm.base import LLM, LLMError
from backend.llm.wire import error_text, normalize_messages


class GeminiLLM(LLM):
    provider = "gemini"

    def _complete(self, messages, *, temperature, max_tokens, json_schema, stop=None) -> str:
        system, turns = normalize_messages(messages)
        config: dict = {
            "temperature": temperature,
            # Gemini 2.5+/3 models spend part of this budget on hidden thinking.
            "maxOutputTokens": max(int(max_tokens), 1024),
        }
        if stop:
            config["stopSequences"] = [s for s in stop if s.strip()][:5]
        if json_schema:
            config["responseMimeType"] = "application/json"
        body: dict = {
            "contents": [
                {
                    "role": "model" if turn["role"] == "assistant" else "user",
                    "parts": [{"text": turn["content"]}],
                }
                for turn in turns
            ],
            "generationConfig": config,
        }
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        base = self.base_url or "https://generativelanguage.googleapis.com/v1beta"
        url = f"{base}/models/{self.model}:generateContent"
        try:
            response = requests.post(
                url,
                headers={"x-goog-api-key": self.api_key, "content-type": "application/json"},
                json=body,
                timeout=self.timeout,
            )
        except requests.ConnectionError as exc:
            raise LLMError(f"Cannot reach Gemini. ({exc.__class__.__name__})") from exc
        except requests.Timeout as exc:
            raise LLMError("Gemini took too long to answer.") from exc
        if response.status_code in (400, 401, 403) and "api key" in error_text(response).lower():
            raise LLMError(f"gemini: the API key was rejected. ({error_text(response)})")
        if response.status_code == 404:
            raise LLMError(f"gemini: model '{self.model}' was not found. ({error_text(response)})")
        if response.status_code == 429:
            raise LLMError(f"gemini: rate limit or quota reached. ({error_text(response)})")
        if not response.ok:
            raise LLMError(f"gemini error {response.status_code}: {error_text(response)}")
        candidates = response.json().get("candidates") or []
        if not candidates:
            raise LLMError("gemini: the reply was empty (it may have been blocked).")
        parts = (candidates[0].get("content") or {}).get("parts") or []
        return "".join(p.get("text", "") for p in parts if not p.get("thought"))
