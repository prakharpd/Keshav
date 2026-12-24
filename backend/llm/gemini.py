"""Google Gemini's generateContent API over plain HTTP."""

import requests

from backend.llm.base import LLM
from backend.llm.wire import split_system

API = "https://generativelanguage.googleapis.com/v1beta"
MIN_TOKENS = 4096  # Gemini spends part of this on hidden thinking


class GeminiLLM(LLM):
    def address(self):
        return self.base_url or API

    def headers(self):
        return {"x-goog-api-key": self.api_key}

    def describe(self):
        reply = requests.get(f"{self.address()}/models/{self.model}", headers=self.headers(), timeout=10)
        reply.raise_for_status()
        return {"context": reply.json().get("inputTokenLimit", 0)}

    def request(self, messages, max_tokens, schema, stream):
        system, turns = split_system(messages)
        contents = [{"role": "model" if turn["role"] == "assistant" else "user",
                     "parts": [{"text": turn["content"]}]} for turn in turns]
        config = {"maxOutputTokens": max(max_tokens, MIN_TOKENS)}
        if schema:
            config["responseMimeType"] = "application/json"
            config["responseJsonSchema"] = schema
        body = {"contents": contents, "generationConfig": config}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        action = "streamGenerateContent?alt=sse" if stream else "generateContent"
        return f"{self.address()}/models/{self.model}:{action}", self.headers(), body

    def reply_text(self, data):
        candidates = data.get("candidates") or [{}]
        parts = (candidates[0].get("content") or {}).get("parts") or []
        return "".join(part.get("text", "") for part in parts if not part.get("thought"))

    def stream_text(self, event):
        return self.reply_text(event)
