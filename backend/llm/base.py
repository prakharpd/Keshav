"""
One simple interface for every model.

The rest of the app only calls:
    llm.chat(messages)            -> text
    llm.stream(messages)          -> text pieces
    llm.json(messages, schema)    -> dict (or None)

It never needs native tool-calling, so a tiny local model and a big cloud
model are driven the same way. Each provider file only knows how to talk
to one kind of server.
"""

import json
from abc import ABC, abstractmethod

from backend.llm.think import parse_json, stream_without_think, strip_think


class LLMError(RuntimeError):
    """Anything that goes wrong while talking to a model. The message is user-readable."""


class LLM(ABC):
    provider = "llm"

    def __init__(self, model, api_key="", base_url="", timeout=180, num_ctx=8192):
        self.model = model
        self.api_key = api_key or ""
        self.base_url = (base_url or "").rstrip("/")
        self.timeout = timeout
        self.num_ctx = num_ctx

    @abstractmethod
    def _complete(self, messages, *, temperature, max_tokens, json_schema, stop=None):
        """Return the raw reply text."""

    def _stream(self, messages, *, temperature, max_tokens):
        """Default: no real streaming, one piece."""
        yield self._complete(messages, temperature=temperature, max_tokens=max_tokens, json_schema=None)

    def chat(self, messages, temperature=0.2, max_tokens=700, json_schema=None, stop=None):
        """`stop`: text that ends the reply early (used to stop a model writing its own tool results)."""
        raw = self._complete(messages, temperature=temperature, max_tokens=max_tokens, json_schema=json_schema, stop=stop)
        return strip_think(raw)

    def stream(self, messages, temperature=0.2, max_tokens=700):
        yield from stream_without_think(self._stream(messages, temperature=temperature, max_tokens=max_tokens))

    def json(self, messages, schema, temperature=0.0, max_tokens=400, retries=1):
        """Ask for a JSON object. Uses server-side schema enforcement when it exists."""
        hint = "Reply with ONE JSON object only, no other text. It must match this schema: " + json.dumps(schema)
        prepared = list(messages) + [{"role": "user", "content": hint}]
        for _ in range(retries + 1):
            data = parse_json(self.chat(prepared, temperature=temperature, max_tokens=max_tokens, json_schema=schema))
            if isinstance(data, dict):
                return data
        return None

    def __repr__(self):
        return f"<{self.__class__.__name__} {self.provider}:{self.model}>"
