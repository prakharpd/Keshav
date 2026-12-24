"""
Anything that speaks the OpenAI chat API: OpenAI, Groq, OpenRouter, Hugging
Face, Together, Mistral, DeepSeek, LM Studio, llama.cpp, vLLM, Ollama's /v1
and your own server.
"""

import requests

from backend.llm.base import LLM

LOCAL_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0")
MIN_TOKENS = 1500  # thinking models spend part of the limit before they answer
CONTEXT_KEYS = ("context_length", "context_window", "max_model_len", "max_context_length", "max_input_tokens")


class OpenAILLM(LLM):
    def headers(self):
        return {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

    def describe(self):
        reply = requests.get(f"{self.base_url}/models", headers=self.headers(), timeout=10)
        reply.raise_for_status()
        for item in reply.json().get("data", []):
            if item.get("id") == self.model:
                return {"context": next((item[key] for key in CONTEXT_KEYS if item.get(key)), 0)}
        return {}

    def request(self, messages, max_tokens, schema, stream):
        body = {"model": self.model, "messages": messages, "stream": stream,
                "max_tokens": max(max_tokens, MIN_TOKENS), "temperature": 0 if schema else 0.3}
        if schema:
            shape = {"name": "reply", "strict": True, "schema": schema}
            body["response_format"] = {"type": "json_schema", "json_schema": shape}
        if any(host in self.base_url for host in LOCAL_HOSTS):
            body["reasoning_effort"] = "none"  # local thinking models are very slow otherwise
        return f"{self.base_url}/chat/completions", self.headers(), body

    def reply_text(self, data):
        choices = data.get("choices") or [{}]
        content = (choices[0].get("message") or {}).get("content") or ""
        if isinstance(content, list):
            content = "".join(part.get("text", "") for part in content)
        return content

    def stream_text(self, event):
        choices = event.get("choices") or [{}]
        return (choices[0].get("delta") or {}).get("content") or ""
