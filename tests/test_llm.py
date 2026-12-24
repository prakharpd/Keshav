"""Each kind of model server is asked in its own way. No server is needed for these."""

import unittest
from unittest.mock import MagicMock, patch

from backend.llm.anthropic import AnthropicLLM
from backend.llm.base import fits
from backend.llm.gemini import GeminiLLM
from backend.llm.http import LLMError, drop_refused, events
from backend.llm.limits import billions, limits_for
from backend.llm.ollama import OllamaLLM
from backend.llm.openai import OpenAILLM

CHAT = [{"role": "system", "content": "be brief"}, {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "hello"}, {"role": "user", "content": "bye"}]
SCHEMA = {"type": "object", "required": ["tool"], "properties": {"tool": {"type": "string", "enum": ["a", "b"]}}}


def body_of(kind, model="m", base="http://localhost:9/v1", thinking=False):
    llm = kind("test", model, "key", base)
    llm.known = {"thinking": thinking}  # what describe() would have found
    return llm.request(CHAT, 100, SCHEMA, False)


class TestRequests(unittest.TestCase):
    def test_ollama_holds_the_model_to_the_schema_and_turns_thinking_off(self):
        body = body_of(OllamaLLM, thinking=True)[2]
        self.assertEqual((body["format"], body["think"], body["options"]["temperature"]), (SCHEMA, False, 0))

    def test_openai_style_servers(self):
        url, headers, body = body_of(OpenAILLM)
        self.assertEqual((url, headers["Authorization"]), ("http://localhost:9/v1/chat/completions", "Bearer key"))
        self.assertEqual(body["response_format"]["json_schema"]["schema"], SCHEMA)
        self.assertEqual(body["reasoning_effort"], "none")  # only for servers on this computer
        self.assertNotIn("reasoning_effort", body_of(OpenAILLM, base="https://api.example.com/v1")[2])

    def test_claude_gets_the_system_text_apart_and_no_temperature(self):
        _url, headers, body = body_of(AnthropicLLM, "claude-sonnet-5-6", base="")
        self.assertEqual((body["system"], body["messages"][0]["role"]), ("be brief", "user"))
        self.assertNotIn("temperature", body)
        self.assertEqual(body["output_config"]["format"]["schema"], SCHEMA)
        self.assertEqual((body["fallbacks"], "anthropic-beta" in headers), ("default", True))
        self.assertNotIn("fallbacks", body_of(AnthropicLLM, "claude-haiku-5-5", base="")[2])

    def test_gemini_calls_the_assistant_model(self):
        url, _headers, body = body_of(GeminiLLM, base="")
        self.assertTrue(url.endswith("/models/m:generateContent"))
        self.assertEqual([turn["role"] for turn in body["contents"]], ["user", "model", "user"])
        self.assertEqual(body["generationConfig"]["responseJsonSchema"], SCHEMA)


class TestReplies(unittest.TestCase):
    def test_a_refused_optional_field_is_dropped_and_tried_again(self):
        body = {"max_tokens": 5, "response_format": {}}
        self.assertTrue(drop_refused(body, "unknown field response_format"))
        self.assertEqual(body, {"max_tokens": 5})
        self.assertFalse(drop_refused(body, "something else"))

    def test_streams_of_both_shapes_are_read(self):
        class Reply:
            def iter_lines(self, decode_unicode):
                return ['data: {"a": 1}', "", "data: [DONE]", '{"b": 2}', "event: ping"]

        self.assertEqual(list(events(Reply())), [{"a": 1}, {"b": 2}])

    def test_an_answer_must_fit_the_schema(self):
        self.assertTrue(fits({"tool": "a"}, SCHEMA))
        self.assertFalse(fits({"tool": "z"}, SCHEMA))
        self.assertFalse(fits(None, SCHEMA))


class TestTooLong(unittest.TestCase):
    def test_text_that_does_not_fit_is_cut_and_tried_again(self):
        good = MagicMock()
        good.json.return_value = {"choices": [{"message": {"content": "fine"}}]}
        refused = LLMError("server error 400: the prompt is longer than the context length")
        llm = OpenAILLM("test", "m", "key", "http://localhost:9/v1")
        with patch("backend.llm.base.send", side_effect=[refused, good]) as sent:
            text = llm.raw([{"role": "user", "content": "start " + "x" * 9000 + " the question?"}], 100)
        second = sent.call_args.args[3]["messages"][0]["content"]
        self.assertEqual(text, "fine")
        self.assertLess(len(second), 6000)
        self.assertTrue(second.startswith("start") and second.endswith("the question?"))

    def test_other_problems_are_not_hidden(self):
        llm = OpenAILLM("test", "m", "key", "http://localhost:9/v1")
        with patch("backend.llm.base.send", side_effect=LLMError("the API key was rejected")):
            self.assertRaises(LLMError, llm.raw, CHAT, 100)


class TestSizes(unittest.TestCase):
    def test_the_size_in_the_name_picks_the_limits(self):
        self.assertEqual((billions("qwen3:1.7b"), billions("751.63M")), (1.7, 0.75163))
        tiers = [limits_for("ollama", name, {}).tier for name in ("qwen3:0.6b", "llama3:8b", "big:70b", "mystery")]
        self.assertEqual(tiers, ["small", "medium", "large", "small"])
        self.assertEqual(limits_for("openai", "gpt-5-mini", {}).tier, "large")

    def test_a_short_memory_model_gets_less_text(self):
        limits = limits_for("ollama", "old:2b", {"context": 4096})
        self.assertEqual((limits.num_ctx, limits.evidence_chars), (4096, 4096))


if __name__ == "__main__":
    unittest.main()
