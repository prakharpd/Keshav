"""Every kind of model connection, over real HTTP, against a pretend server (tests/fake_server.py)."""

import unittest
from unittest.mock import patch

from backend.agent import assistant
from backend.agent.session import Session
from backend.llm import registry, state
from backend.llm.anthropic import AnthropicLLM
from backend.llm.gemini import GeminiLLM
from backend.llm.http import LLMError
from backend.llm.ollama import OllamaLLM
from backend.llm.openai import OpenAILLM
from backend.llm.providers import PROVIDERS
from tests import fake_server

CHAT = [{"role": "system", "content": "be brief"}, {"role": "user", "content": "hi"}]
SCHEMA = {"type": "object", "required": ["tool"], "properties": {"tool": {"type": "string", "enum": ["a", "b"]}}}
KINDS = (OllamaLLM, OpenAILLM, AnthropicLLM, GeminiLLM)


class WithServer(unittest.TestCase):
    def setUp(self):
        self.server, self.address = fake_server.start()
        self.addCleanup(fake_server.stop, self.server)

    def model(self, kind, name="m", key="key"):
        return kind("test", name, key, self.address)


class TestEveryKind(WithServer):
    def test_it_writes_streams_and_chooses(self):
        for kind in KINDS:
            with self.subTest(kind.__name__):
                llm = self.model(kind)
                self.assertEqual(llm.write(CHAT), "Hello")
                self.assertEqual("".join(llm.stream(CHAT)), "Hello")
                self.assertEqual(llm.choose(CHAT, SCHEMA), {"tool": "a"})

    def test_a_wrong_key_and_a_missing_model_are_said_plainly(self):
        for kind in KINDS[1:]:
            with self.subTest(kind.__name__):
                with self.assertRaisesRegex(LLMError, "API key was rejected"):
                    self.model(kind, key="wrong").write(CHAT)
        for kind in KINDS:
            with self.subTest(kind.__name__):
                with self.assertRaisesRegex(LLMError, "not found"):
                    self.model(kind, "missing").write(CHAT)

    def test_a_busy_server_is_asked_again(self):
        with patch("backend.llm.http.BUSY_WAITS", (0, 0)):
            for kind in (OpenAILLM, AnthropicLLM):
                self.server.asked.clear()
                llm = self.model(kind, "busy")
                self.assertEqual(llm.write(CHAT), "Hello")
                self.assertEqual(len(self.server.asked), 2)

    def test_a_server_without_schemas_is_asked_in_words(self):
        self.assertEqual(self.model(OpenAILLM, "plain").choose(CHAT, SCHEMA), {"tool": "a"})
        self.assertNotIn("response_format", self.server.asked[-1])

    def test_a_server_that_is_off(self):
        llm = OllamaLLM("test", "m", "", "http://127.0.0.1:9")
        llm.known = {}  # each knock on a closed door takes Windows 2 seconds, one is enough here
        with self.assertRaisesRegex(LLMError, "Cannot reach test .* Is it running"):
            llm.write(CHAT)


class TestEveryProvider(WithServer):
    def setUp(self):
        super().setUp()
        self.use(patch.dict(state.current, {"provider": "ollama", "model": ""}))
        self.use(patch.dict(state.api_keys, {}, clear=True))
        self.use(patch.dict(registry.made, {}, clear=True))

    def use(self, change):
        change.start()
        self.addCleanup(change.stop)

    def test_each_one_can_be_chosen_and_answers(self):
        for name, spec in PROVIDERS.items():
            with self.subTest(name), patch.dict(spec, {"base_url": self.address}), \
                    patch("backend.config.OLLAMA_HOST", self.address):
                state.set_provider(name, "m", "key")
                self.assertEqual(registry.get_llm().write(CHAT), "Hello")

    def test_a_missing_key_is_said_before_anything_is_sent(self):
        for name in ("openai", "anthropic", "gemini", "huggingface"):
            state.set_provider(name)
            with self.assertRaisesRegex(LLMError, f"No API key set for {name}"):
                registry.get_llm()
        self.assertEqual(self.server.asked, [])

    def test_a_whole_message_from_start_to_end(self):
        for name in ("openai", "anthropic", "gemini", "huggingface"):
            with self.subTest(name), patch.dict(PROVIDERS[name], {"base_url": self.address}), \
                    patch.object(assistant, "session", Session(path=None)):
                state.set_provider(name, "m", "key")
                events = list(assistant.handle("hello there my friend"))
                self.assertEqual([e["text"] for e in events if e["type"] == "answer"], ["Hello"])


if __name__ == "__main__":
    unittest.main()
