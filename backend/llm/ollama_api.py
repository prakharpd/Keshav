"""Ollama (local open-weight models, and Ollama's :cloud models)."""

import json

import requests

from backend.llm.base import LLM, LLMError
from backend.llm.ollama_think import THINKING_CACHE, can_think
from backend.llm.wire import error_text


class OllamaLLM(LLM):
    provider = "ollama"

    def _url(self, path):
        return f"{self.base_url or 'http://localhost:11434'}{path}"

    def _can_think(self):
        return can_think(self._url(""), self.model)

    def _body(self, messages, *, temperature, max_tokens, json_schema, stream, think, stop=None):
        body = {
            "model": self.model,
            "messages": [
                {"role": m.get("role") or "user", "content": str(m.get("content") or "")}
                for m in messages
            ],
            "stream": stream,
            "options": {
                "temperature": temperature,
                "num_ctx": self.num_ctx,
                "num_predict": max_tokens,
            },
        }
        if stop:
            body["options"]["stop"] = list(stop)
        if json_schema:
            body["format"] = json_schema
        if think:
            body["think"] = False
        return body

    def _post(self, body, *, stream):
        try:
            return requests.post(
                self._url("/api/chat"), json=body, timeout=self.timeout, stream=stream
            )
        except requests.ConnectionError as exc:
            raise LLMError(
                f"Cannot reach Ollama at {self._url('')}. Is it running? ({exc.__class__.__name__})"
            ) from exc
        except requests.Timeout as exc:
            raise LLMError("Ollama took too long to answer.") from exc

    def _complete(self, messages, *, temperature, max_tokens, json_schema, stop=None):
        think = self._can_think()
        body = self._body(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_schema=json_schema,
            stream=False,
            think=think,
            stop=stop,
        )
        response = self._post(body, stream=False)
        if response.status_code == 400 and "think" in error_text(response).lower():
            THINKING_CACHE[(self._url(""), self.model)] = False
            body.pop("think", None)
            response = self._post(body, stream=False)
        if not response.ok:
            raise LLMError(f"Ollama error {response.status_code}: {error_text(response)}")
        message = (response.json().get("message") or {})
        return message.get("content") or ""

    def _stream(self, messages, *, temperature, max_tokens):
        body = self._body(
            messages,
            temperature=temperature,
            max_tokens=max_tokens,
            json_schema=None,
            stream=True,
            think=self._can_think(),
        )
        response = self._post(body, stream=True)
        if not response.ok:
            raise LLMError(f"Ollama error {response.status_code}: {error_text(response)}")
        response.encoding = "utf-8"
        with response:
            for line in response.iter_lines(decode_unicode=True):
                if not line:
                    continue
                try:
                    chunk = json.loads(line)
                except ValueError:
                    continue
                piece = (chunk.get("message") or {}).get("content") or ""
                if piece:
                    yield piece
                if chunk.get("done"):
                    break
