"""
One simple way to talk to every model.

    llm.write(messages)           -> text
    llm.stream(messages)          -> text pieces
    llm.choose(messages, schema)  -> a dict that fits the schema, or {}

The harness never uses a model's own tool calling. It asks for a small JSON
object instead, so a 0.6B local model and a big cloud model work the same way.
Each adapter file only knows how one kind of server wants to be asked.
"""

import json

from backend.llm.http import LLMError, events, send
from backend.llm.limits import limits_for
from backend.llm.shorten import shortened, too_long
from backend.llm.think import parse_json, stream_without_think, strip_think

MOST_CUTS = 4
HINT = "Answer with ONE JSON object and nothing else. It must fit this schema:\n"


class LLM:
    def __init__(self, provider, model, api_key="", base_url=""):
        self.provider = provider
        self.model = model
        self.api_key = api_key or ""
        self.base_url = (base_url or "").rstrip("/")
        self.known = None  # what describe() found
        self.found_limits = None

    # every adapter fills these in
    def request(self, messages, max_tokens, schema, stream):
        """(url, headers, body) for one call."""
        raise NotImplementedError

    def reply_text(self, data):
        raise NotImplementedError

    def stream_text(self, event):
        raise NotImplementedError

    def describe(self):
        """What the server says about the model: context, billions, thinking."""
        return {}

    @property
    def info(self):
        if self.known is None:
            try:
                self.known = self.describe()
            except Exception:
                return {}  # not reachable now, ask again next time
        return self.known

    @property
    def limits(self):
        if self.found_limits is None:
            self.found_limits = limits_for(self.provider, self.model, self.info)
        return self.found_limits

    def ask(self, messages, max_tokens, schema=None, stream=False):
        """Sends it, with less text each time the model says it does not fit."""
        for tries_left in range(MOST_CUTS, -1, -1):
            url, headers, body = self.request(messages, max_tokens, schema, stream)
            try:
                return send(self.provider, url, headers, body, stream=stream)
            except LLMError as problem:
                if not (tries_left and too_long(problem)):
                    raise
                messages = shortened(messages)

    def raw(self, messages, max_tokens, schema=None):
        response = self.ask(messages, max_tokens, schema)
        return strip_think(self.reply_text(response.json()))

    def write(self, messages, max_tokens=0):
        return self.raw(messages, max_tokens or self.limits.answer_tokens)

    def stream(self, messages, max_tokens=0):
        with self.ask(messages, max_tokens or self.limits.answer_tokens, stream=True) as response:
            pieces = (self.stream_text(event) for event in events(response))
            yield from stream_without_think(pieces)

    def choose(self, messages, schema, max_tokens=300):
        data = parse_json(self.raw(messages, max_tokens, schema))
        if fits(data, schema):
            return data
        # the server did not hold the model to the schema: ask in words
        last = messages[-1]
        asked = dict(last, content=last["content"] + "\n\n" + HINT + json.dumps(schema))
        data = parse_json(self.raw(messages[:-1] + [asked], max_tokens))
        return data if fits(data, schema) else {}


def fits(data, schema):
    """Enough of a schema check for our small objects: required keys and fixed choices."""
    if not isinstance(data, dict):
        return False
    if any(key not in data for key in schema.get("required", [])):
        return False
    for key, rule in schema.get("properties", {}).items():
        if "enum" in rule and data.get(key) not in rule["enum"]:
            return False
    return True
