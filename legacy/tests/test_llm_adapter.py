import unittest
from unittest.mock import MagicMock, patch

from backend.agent.llm_client import complete, turn_from_react, turn_from_tool_calls
from backend.agent.model_profile import get_model_profile
from backend.mcp.mcp_server import openai_tool_schemas


class TestTurnHelpers(unittest.TestCase):
    def test_react_tool_step(self):
        raw = (
            "Thought: I need live news.\n"
            "Action: web_search\n"
            'Action Input: {"query": "latest news"}'
        )
        turn = turn_from_react(raw)
        self.assertEqual(turn.step["kind"], "tool")
        self.assertEqual(turn.step["name"], "web_search")
        self.assertEqual(turn.step["args"]["query"], "latest news")

    def test_react_final_step(self):
        turn = turn_from_react("Thought: Done.\nFinal Answer: Storm hits the coast.")
        self.assertEqual(turn.step["kind"], "final")
        self.assertEqual(turn.step["text"], "Storm hits the coast.")

    def test_json_tool_calls_become_the_same_step(self):
        turn = turn_from_tool_calls(
            [{"name": "web_search", "args": {"query": "bbc"}, "id": "call_1"}]
        )
        self.assertEqual(turn.step["kind"], "tool")
        self.assertEqual(turn.step["name"], "web_search")
        self.assertEqual(turn.step["args"]["query"], "bbc")
        self.assertEqual(turn.tool_call_id, "call_1")

    def test_empty_tool_calls_are_final(self):
        turn = turn_from_tool_calls([], "Here is the answer.")
        self.assertEqual(turn.step["kind"], "final")
        self.assertEqual(turn.step["text"], "Here is the answer.")


class TestCompleteAdapter(unittest.TestCase):
    @patch("backend.agent.llm_client.requests.post")
    def test_ollama_complete_parses_react(self, post):
        payload = {
            "message": {
                "content": (
                    "Thought: search\nAction: web_search\n"
                    'Action Input: {"query": "news"}'
                )
            }
        }
        response = MagicMock()
        response.json.return_value = payload
        response.raise_for_status.return_value = None
        post.return_value = response

        with patch("backend.agent.llm_client.provider_state") as state:
            state.ACTIVE_PROVIDER = "ollama"
            state.get_active_model.return_value = "qwen3:1.7b"
            turn = complete([{"role": "user", "content": "latest news"}])
        self.assertEqual(turn.step["kind"], "tool")
        self.assertEqual(turn.step["name"], "web_search")

    @patch("backend.agent.llm_client.get_model_profile")
    @patch("backend.agent.models.get_chat_model")
    def test_cloud_complete_returns_model_turn(self, get_chat_model, get_profile):
        # get_chat_model is imported inside _complete_json_tools from models.
        from backend.agent.model_profile import ModelProfile

        get_profile.return_value = ModelProfile(
            style="json_tools",
            tier="autonomous",
            disable_think=False,
            cap_snapshot=False,
            max_tool_steps=20,
            temperature=0.2,
            num_ctx=8192,
            num_predict=1024,
        )
        llm = MagicMock()
        bound = MagicMock()
        llm.bind_tools.return_value = bound
        get_chat_model.return_value = llm
        response = MagicMock()
        response.content = ""
        response.tool_calls = [
            {"name": "web_search", "args": {"query": "news"}, "id": "c1"}
        ]
        bound.invoke.return_value = response

        with patch("backend.agent.llm_client.provider_state") as state:
            state.ACTIVE_PROVIDER = "openai"
            state.get_active_model.return_value = "gpt-4o"
            turn = complete([{"role": "user", "content": "latest news"}])
        self.assertEqual(turn.step["kind"], "tool")
        self.assertEqual(turn.step["name"], "web_search")
        self.assertEqual(turn.tool_call_id, "c1")
        llm.bind_tools.assert_called_once()


class TestToolSchemas(unittest.TestCase):
    def test_openai_schema_includes_web_search(self):
        schemas = openai_tool_schemas()
        names = [item["function"]["name"] for item in schemas]
        self.assertIn("web_search", names)
        self.assertIn("open_page", names)
        search = next(item for item in schemas if item["function"]["name"] == "web_search")
        self.assertEqual(
            search["function"]["parameters"]["properties"]["query"]["type"],
            "string",
        )


class TestProfileTiers(unittest.TestCase):
    def test_small_local_is_strict_react(self):
        profile = get_model_profile("ollama", "qwen3:1.7b")
        self.assertEqual(profile.tier, "strict")
        self.assertEqual(profile.style, "text_react")
        self.assertTrue(profile.disable_think)

    def test_large_local_is_guided(self):
        profile = get_model_profile("ollama", "qwen2.5:14b")
        self.assertEqual(profile.tier, "guided")
        self.assertEqual(profile.style, "text_react")

    def test_cloud_is_autonomous_json(self):
        profile = get_model_profile("anthropic", "claude-haiku-4-5")
        self.assertEqual(profile.tier, "autonomous")
        self.assertEqual(profile.style, "json_tools")


if __name__ == "__main__":
    unittest.main()
