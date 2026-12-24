import unittest

from backend.llm.base import LLM


class FakeLLM(LLM):
    """A model that returns scripted replies, to test the shared JSON logic."""

    provider = "fake"

    def __init__(self, replies):
        super().__init__(model="fake", base_url="", api_key="")
        self.replies = list(replies)
        self.calls = []

    def _complete(self, messages, *, temperature, max_tokens, json_schema, stop=None):
        self.calls.append({"messages": messages, "stop": stop, "schema": json_schema})
        return self.replies.pop(0)


class TestJsonRetry(unittest.TestCase):
    def test_json_returns_dict(self):
        llm = FakeLLM(['{"x": 2}'])
        self.assertEqual(llm.json([{"role": "user", "content": "q"}], {"type": "object"}), {"x": 2})

    def test_json_retries_once_then_gives_up(self):
        llm = FakeLLM(["garbage", "still garbage"])
        self.assertIsNone(llm.json([{"role": "user", "content": "q"}], {"type": "object"}))
        self.assertEqual(len(llm.calls), 2)

    def test_json_retry_can_succeed(self):
        llm = FakeLLM(["garbage", '{"ok": true}'])
        self.assertEqual(llm.json([{"role": "user", "content": "q"}], {"type": "object"}), {"ok": True})

    def test_stop_is_passed_down(self):
        llm = FakeLLM(["hi"])
        llm.chat([{"role": "user", "content": "q"}], stop=["Observation:"])
        self.assertEqual(llm.calls[0]["stop"], ["Observation:"])


if __name__ == "__main__":
    unittest.main()
