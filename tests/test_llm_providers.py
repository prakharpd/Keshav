from unittest.mock import MagicMock, patch
import json
import unittest

from backend.llm.base import LLMError


def _response(status=200, payload=None, text=""):
    r = MagicMock()
    r.status_code = status
    r.ok = status < 400
    r.json.return_value = payload or {}
    r.text = text or json.dumps(payload or {})
    return r


class TestOpenAICompat(unittest.TestCase):
    def _llm(self, model="some-model"):
        from backend.llm.openai_compat import OpenAICompatLLM

        return OpenAICompatLLM(model, base_url="https://api.openai.com/v1", api_key="k")

    @patch("backend.llm.openai_post.requests.post")
    def test_reasoning_models_use_max_completion_tokens(self, post):
        post.return_value = _response(payload={"choices": [{"message": {"content": "ok"}}]})
        self._llm("gpt-5-mini").chat([{"role": "user", "content": "hi"}])
        body = post.call_args.kwargs["json"]
        self.assertIn("max_completion_tokens", body)
        self.assertNotIn("max_tokens", body)
        self.assertNotIn("temperature", body)

    @patch("backend.llm.openai_post.requests.post")
    def test_drops_a_field_the_server_rejects(self, post):
        post.side_effect = [
            _response(400, {"error": {"message": "Unsupported parameter: 'stop'"}}),
            _response(payload={"choices": [{"message": {"content": "fine"}}]}),
        ]
        out = self._llm().chat([{"role": "user", "content": "hi"}], stop=["X"])
        self.assertEqual(out, "fine")
        self.assertNotIn("stop", post.call_args.kwargs["json"])

    @patch("backend.llm.openai_post.requests.post")
    def test_bad_key_gives_clear_error(self, post):
        post.return_value = _response(401, {"error": {"message": "bad key"}})
        with self.assertRaises(LLMError) as ctx:
            self._llm().chat([{"role": "user", "content": "hi"}])
        self.assertIn("key", str(ctx.exception).lower())


class TestAnthropic(unittest.TestCase):
    @patch("backend.llm.anthropic_api.requests.post")
    def test_request_shape(self, post):
        from backend.llm.anthropic_api import AnthropicLLM

        post.return_value = _response(payload={"content": [{"type": "text", "text": "Hello"}]})
        llm = AnthropicLLM(model="claude-haiku-5-5", base_url="", api_key="k")
        out = llm.chat(
            [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}],
            stop=["Observation:"],
        )
        self.assertEqual(out, "Hello")
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs["headers"]["x-api-key"], "k")
        self.assertEqual(kwargs["json"]["system"], "sys")
        self.assertEqual(kwargs["json"]["messages"][0]["role"], "user")
        self.assertEqual(kwargs["json"]["stop_sequences"], ["Observation:"])

    @patch("backend.llm.anthropic_api.requests.post")
    def test_retries_without_temperature(self, post):
        from backend.llm.anthropic_api import AnthropicLLM

        post.side_effect = [
            _response(400, {"error": {"message": "temperature is not supported"}}),
            _response(payload={"content": [{"type": "text", "text": "ok"}]}),
        ]
        out = AnthropicLLM(model="m", base_url="", api_key="k").chat([{"role": "user", "content": "hi"}])
        self.assertEqual(out, "ok")
        self.assertNotIn("temperature", post.call_args.kwargs["json"])


class TestGemini(unittest.TestCase):
    @patch("backend.llm.gemini_api.requests.post")
    def test_request_shape(self, post):
        from backend.llm.gemini_api import GeminiLLM

        post.return_value = _response(
            payload={"candidates": [{"content": {"parts": [{"text": "Hi there"}]}}]}
        )
        out = GeminiLLM(model="gemini-3.5-flash", base_url="", api_key="k").chat(
            [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}]
        )
        self.assertEqual(out, "Hi there")
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs["headers"]["x-goog-api-key"], "k")
        self.assertEqual(kwargs["json"]["systemInstruction"]["parts"][0]["text"], "sys")
        self.assertEqual(kwargs["json"]["contents"][0]["role"], "user")


class TestOllama(unittest.TestCase):
    @patch("backend.llm.ollama_api.requests.post")
    @patch("backend.llm.ollama_api.OllamaLLM._can_think", return_value=False)
    def test_schema_and_stop_are_sent(self, _think, post):
        from backend.llm.ollama_api import OllamaLLM

        post.return_value = _response(payload={"message": {"content": '{"a":1}'}})
        llm = OllamaLLM(model="m", base_url="http://localhost:11434", api_key="")
        llm.chat([{"role": "user", "content": "q"}], json_schema={"type": "object"}, stop=["Observation:"])
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["format"], {"type": "object"})
        self.assertEqual(body["options"]["stop"], ["Observation:"])
        self.assertNotIn("think", body)


if __name__ == "__main__":
    unittest.main()
