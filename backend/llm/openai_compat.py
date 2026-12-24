"""
Anything that speaks the OpenAI chat API: OpenAI, Groq, OpenRouter,
Hugging Face router, Together, Mistral, DeepSeek, LM Studio, llama.cpp,
vLLM, Ollama's /v1 endpoint, and your own server.
"""

import json
from backend.llm.base import LLM, LLMError
from backend.llm.openai_post import check_reply, post_chat
from backend.llm.wire import iter_sse

# OpenAI's reasoning models want max_completion_tokens and only accept the default temperature.
_REASONING_PREFIXES = ("gpt-5", "o1", "o3", "o4")


class OpenAICompatLLM(LLM):
    provider = "openai"

    def _is_openai_reasoning(self):
        return "api.openai.com" in self.base_url and self.model.lower().startswith(
            _REASONING_PREFIXES
        )

    def _headers(self):
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _body(self, messages, *, temperature, max_tokens, json_schema, stream, stop=None):
        body = {
            "model": self.model,
            "messages": [
                {"role": m.get("role") or "user", "content": str(m.get("content") or "")}
                for m in messages
            ],
            "stream": stream,
        }
        # Thinking models spend part of the limit on hidden reasoning, so never go too low.
        # It is only a cap: normal models still stop when they are done.
        budget = max(max_tokens, 1500)
        if self._is_openai_reasoning():
            body["max_completion_tokens"] = budget
        else:
            body["max_tokens"] = budget
            body["temperature"] = temperature
        if json_schema:
            body["response_format"] = {"type": "json_object"}
        if stop:
            body["stop"] = list(stop)[:4]
        return body

    def _post(self, body, stream):
        return post_chat(f"{self.base_url}/chat/completions", self._headers(), body, self.timeout, stream)

    def _check(self, response):
        check_reply(response, self.provider, self.model)

    def _complete(self, messages, *, temperature, max_tokens, json_schema, stop=None):
        body = self._body(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_schema=json_schema,
            stream=False,
            stop=stop,
        )
        response = self._post(body, False)
        self._check(response)
        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise LLMError(f"{self.provider}: the reply had no choices.")
        content = (choices[0].get("message") or {}).get("content")
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") for part in content if isinstance(part, dict)
            )
        return content or ""

    def _stream(self, messages, *, temperature, max_tokens):
        body = self._body(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_schema=None,
            stream=True,
        )
        response = self._post(body, True)
        self._check(response)
        with response:
            for payload in iter_sse(response):
                if payload == "[DONE]":
                    break
                try:
                    chunk = json.loads(payload)
                except ValueError:
                    continue
                for choice in chunk.get("choices") or []:
                    piece = (choice.get("delta") or {}).get("content") or ""
                    if piece:
                        yield piece
