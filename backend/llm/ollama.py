"""Ollama: open-weight models on this computer, and Ollama's cloud models."""

import os

import requests

from backend.llm.base import LLM
from backend.llm.limits import billions

NUM_CTX = int(os.environ.get("OLLAMA_NUM_CTX", "0"))  # 0 = decided from the model


class OllamaLLM(LLM):
    def describe(self):
        reply = requests.post(f"{self.base_url}/api/show", json={"model": self.model}, timeout=10)
        reply.raise_for_status()
        data = reply.json()
        extra = data.get("model_info") or {}
        return {
            "context": next((v for k, v in extra.items() if k.endswith(".context_length")), 0),
            "billions": billions((data.get("details") or {}).get("parameter_size")),
            "thinking": "thinking" in (data.get("capabilities") or []),
        }

    def request(self, messages, max_tokens, schema, stream):
        options = {"num_ctx": NUM_CTX or self.limits.num_ctx, "num_predict": max_tokens,
                   "temperature": 0 if schema else 0.3}
        body = {"model": self.model, "messages": messages, "stream": stream, "options": options}
        if schema:
            body["format"] = schema
        if self.info.get("thinking"):
            body["think"] = False  # thinking doubled the wait and did not choose better
        return f"{self.base_url}/api/chat", {}, body

    def reply_text(self, data):
        return (data.get("message") or {}).get("content") or ""

    def stream_text(self, event):
        return (event.get("message") or {}).get("content") or ""
