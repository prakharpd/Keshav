import unittest

from backend.llm.profile import detect_tier, get_profile
from backend.llm.providers import PROVIDERS
from backend.llm.think import parse_json, strip_think
from backend.llm.wire import normalize_messages


class TestHelpers(unittest.TestCase):
    def test_strip_think_removes_reasoning(self):
        self.assertEqual(strip_think("<think>hmm</think>Hello"), "Hello")
        self.assertEqual(strip_think("Hello"), "Hello")

    def test_strip_think_unclosed_block_is_dropped(self):
        self.assertEqual(strip_think("Hi <think>still thinking"), "Hi")

    def test_parse_json_plain_fenced_and_noisy(self):
        self.assertEqual(parse_json('{"a": 1}'), {"a": 1})
        self.assertEqual(parse_json('```json\n{"a": 1}\n```'), {"a": 1})
        self.assertEqual(parse_json('Sure! {"a": 1} hope that helps'), {"a": 1})
        self.assertIsNone(parse_json("not json"))

    def test_normalize_messages_merges_and_alternates(self):
        system, turns = normalize_messages(
            [
                {"role": "system", "content": "be nice"},
                {"role": "user", "content": "a"},
                {"role": "user", "content": "b"},
                {"role": "assistant", "content": "c"},
            ]
        )
        self.assertEqual(system, "be nice")
        self.assertEqual([t["role"] for t in turns], ["user", "assistant"])
        self.assertIn("a", turns[0]["content"])
        self.assertIn("b", turns[0]["content"])

    def test_normalize_messages_starts_with_user(self):
        _, turns = normalize_messages([{"role": "assistant", "content": "hello"}])
        self.assertEqual(turns[0]["role"], "user")


class TestProfiles(unittest.TestCase):
    def test_small_local_model_is_small(self):
        self.assertEqual(detect_tier("ollama", "qwen3:1.7b"), "small")
        self.assertEqual(detect_tier("ollama", "llama3.2:3b"), "small")

    def test_mid_and_big_local_models(self):
        self.assertEqual(detect_tier("ollama", "llama3-groq-tool-use:8b"), "medium")
        self.assertEqual(detect_tier("ollama", "gemma3:27b"), "large")

    def test_cloud_models_are_large(self):
        self.assertEqual(detect_tier("openai", "gpt-5-mini"), "large")
        self.assertEqual(detect_tier("anthropic", "claude-haiku-5-5"), "large")
        self.assertEqual(detect_tier("ollama", "gpt-oss:120b-cloud"), "large")

    def test_small_profile_limits_work(self):
        small, large = get_profile("ollama", "qwen3:1.7b"), get_profile("openai", "gpt-5-mini")
        self.assertLess(small.evidence_chars, large.evidence_chars)
        self.assertLess(small.max_steps, large.max_steps)


class TestProviders(unittest.TestCase):
    def test_every_provider_has_what_the_registry_needs(self):
        for name, spec in PROVIDERS.items():
            self.assertIn("kind", spec, name)
            self.assertIn("needs_key", spec, name)

    def test_main_providers_exist(self):
        for name in ("ollama", "openai", "anthropic", "gemini", "groq", "openrouter", "huggingface"):
            self.assertIn(name, PROVIDERS)


if __name__ == "__main__":
    unittest.main()
