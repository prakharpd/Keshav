import unittest
from contextlib import contextmanager
from unittest.mock import patch

from backend.agent.agent_core import DesktopAgent
from backend.agent.llm_client import ModelTurn
from backend.agent.model_profile import get_model_profile

# Recipes must skip complete() on every talk style / tier.
_PROFILE_CASES = (
    ("ollama", "qwen3:1.7b", "strict", "text_react"),
    ("ollama", "qwen3:14b", "guided", "text_react"),
    ("openai", "gpt-4o", "autonomous", "json_tools"),
)

_FLIPKART_LAPTOP = "what is the cheapest laptop in flipkart"
_WEATHER = "what is the tempeerature in new delhi"
_IMAGES = "show me 2 images of eren yeager"
_IDENTITY = "so who are you?"
_FLIPKART_LISTING = (
    "PRODUCTS (1):\n"
    "1. Acer Aspire 3 Laptop | ₹32,990 | "
    "https://www.flipkart.com/acer-aspire/p/itmabc123"
)
_WEATHER_READING = {
    "place": "New Delhi, Delhi",
    "temp_c": "22",
    "feels_c": "21",
    "desc": "Haze",
    "humidity": "48",
}


@contextmanager
def active_profile(provider: str, model: str):
    with patch("backend.agent.provider_state.ACTIVE_PROVIDER", provider):
        with patch("backend.agent.provider_state.ACTIVE_MODEL", model):
            yield


def _answers(events):
    return [event["text"] for event in events if event.get("type") == "answer"]


class TestModelProfile(unittest.TestCase):
    def test_ollama_qwen3_uses_text_react_and_disables_think(self):
        profile = get_model_profile("ollama", "qwen3:1.7b")
        self.assertEqual(profile.style, "text_react")
        self.assertEqual(profile.tier, "strict")
        self.assertTrue(profile.disable_think)
        self.assertTrue(profile.cap_snapshot)

    def test_guided_local_7b_plus(self):
        profile = get_model_profile("ollama", "qwen3:14b")
        self.assertEqual(profile.style, "text_react")
        self.assertEqual(profile.tier, "guided")

    def test_openai_uses_json_tools(self):
        profile = get_model_profile("openai", "gpt-4o")
        self.assertEqual(profile.style, "json_tools")
        self.assertEqual(profile.tier, "autonomous")
        self.assertFalse(profile.disable_think)
        self.assertFalse(profile.cap_snapshot)

    def test_claude_uses_json_tools(self):
        profile = get_model_profile("anthropic", "claude-haiku-4-5")
        self.assertEqual(profile.style, "json_tools")
        self.assertEqual(profile.tier, "autonomous")

    def test_groq_uses_json_tools_like_other_cloud(self):
        profile = get_model_profile("groq", "llama-3.3-70b-versatile")
        self.assertEqual(profile.style, "json_tools")
        self.assertEqual(profile.tier, "autonomous")

    def test_unknown_provider_defaults_small(self):
        profile = get_model_profile("mystery", "some-local-7b")
        self.assertEqual(profile.style, "text_react")
        self.assertEqual(profile.tier, "guided")
        self.assertFalse(profile.disable_think)


class TestRecipeProfileInvariant(unittest.TestCase):
    """Switching models cannot skip Python jobs. complete() is the talk adapter."""

    def test_identity_never_calls_complete(self):
        for provider, model, tier, style in _PROFILE_CASES:
            with self.subTest(provider=provider, model=model, tier=tier, style=style):
                with active_profile(provider, model):
                    with patch("backend.agent.agent_core.complete") as complete:
                        with patch(
                            "backend.agent.recipes.finish_answer",
                            side_effect=lambda text: text,
                        ):
                            events = list(DesktopAgent().run(_IDENTITY))
                complete.assert_not_called()
                answers = _answers(events)
                self.assertTrue(answers)
                self.assertIn("Keshav", answers[0])
                self.assertNotIn("bing.com", answers[0].lower())

    def test_shop_never_calls_complete_and_searches_product_query(self):
        def fake_dispatch(name, args=None, approved=False):
            if name == "open_page":
                return "Opened flipkart"
            if name == "read_page":
                return _FLIPKART_LISTING
            return ""

        for provider, model, tier, style in _PROFILE_CASES:
            with self.subTest(provider=provider, model=model, tier=tier, style=style):
                with active_profile(provider, model):
                    with patch("backend.agent.agent_core.complete") as complete:
                        with patch(
                            "backend.agent.shop_reply.dispatch",
                            side_effect=fake_dispatch,
                        ) as dispatch:
                            with patch(
                                "backend.agent.shop_reply.finish_answer",
                                side_effect=lambda text: text,
                            ):
                                with patch(
                                    "backend.agent.shop_reply.browser_frame_event",
                                    return_value=None,
                                ):
                                    events = list(DesktopAgent().run(_FLIPKART_LAPTOP))
                complete.assert_not_called()
                open_calls = [
                    call
                    for call in dispatch.call_args_list
                    if call.args and call.args[0] == "open_page"
                ]
                self.assertTrue(open_calls)
                url = (open_calls[0].args[1] or {}).get("url") or ""
                self.assertIn("flipkart", url.lower())
                self.assertIn("q=laptop", url.lower())
                self.assertNotIn("what+is", url.lower())
                answers = _answers(events)
                self.assertTrue(answers)
                self.assertIn("32,990", answers[0])

    def test_weather_never_calls_complete_and_uses_observed_temp(self):
        for provider, model, tier, style in _PROFILE_CASES:
            with self.subTest(provider=provider, model=model, tier=tier, style=style):
                with active_profile(provider, model):
                    with patch("backend.agent.agent_core.complete") as complete:
                        with patch(
                            "backend.agent.weather_reply.fetch_weather",
                            return_value=_WEATHER_READING,
                        ):
                            with patch(
                                "backend.agent.weather_reply.dispatch",
                                return_value="Opened wttr.in",
                            ):
                                with patch(
                                    "backend.agent.weather_reply.finish_answer",
                                    side_effect=lambda text: text,
                                ):
                                    with patch(
                                        "backend.agent.weather_reply.browser_frame_event",
                                        return_value=None,
                                    ):
                                        events = list(DesktopAgent().run(_WEATHER))
                complete.assert_not_called()
                answers = _answers(events)
                self.assertTrue(answers)
                self.assertIn("22°C", answers[0])

    def test_images_never_call_complete(self):
        def fake_dispatch(name, args=None, approved=False):
            if name == "open_page":
                return "Opened bing images"
            if name == "snapshot_page":
                return '[12] img "Eren Yeager anime"'
            return "Saved D:/downloads/eren.png"

        for provider, model, tier, style in _PROFILE_CASES:
            with self.subTest(provider=provider, model=model, tier=tier, style=style):
                with active_profile(provider, model):
                    with patch("backend.agent.agent_core.complete") as complete:
                        with patch(
                            "backend.agent.image_reply.dispatch",
                            side_effect=fake_dispatch,
                        ):
                            with patch(
                                "backend.agent.image_reply.finish_answer",
                                side_effect=lambda text: text,
                            ):
                                with patch(
                                    "backend.agent.image_reply.browser_frame_event",
                                    return_value=None,
                                ):
                                    with patch(
                                        "backend.agent.image_reply.image_file_exists",
                                        return_value=True,
                                    ):
                                        events = list(DesktopAgent().run(_IMAGES))
                complete.assert_not_called()
                self.assertTrue(_answers(events))


class TestChatNoBrowseJson(unittest.TestCase):
    def test_fake_cloud_json_web_search_refused_on_chat(self):
        profile = get_model_profile("openai", "gpt-4o")
        complete_mock = patch("backend.agent.agent_core.complete")
        dispatch_mock = patch("backend.agent.agent_core.dispatch")
        with complete_mock as complete, dispatch_mock as dispatch:
            complete.side_effect = [
                ModelTurn(
                    raw="",
                    step={
                        "kind": "tool",
                        "name": "web_search",
                        "args": {"query": "so"},
                    },
                    tool_call_id="call_web_search",
                ),
                ModelTurn(
                    raw="Hello.",
                    step={"kind": "final", "text": "Hello — I am Keshav."},
                ),
            ]
            with active_profile("openai", "gpt-4o"):
                with patch(
                    "backend.agent.agent_core.get_model_profile", return_value=profile
                ):
                    with patch(
                        "backend.agent.agent_core.finish_answer",
                        side_effect=lambda text: text,
                    ):
                        with patch(
                            "backend.agent.agent_core.soul_text", return_value=""
                        ):
                            with patch(
                                "backend.agent.agent_core.history_messages",
                                return_value=[],
                            ):
                                events = list(DesktopAgent().run("hi"))
        dispatch.assert_not_called()
        self.assertGreaterEqual(complete.call_count, 1)
        answers = _answers(events)
        self.assertTrue(answers)
        self.assertNotIn("bing.com", answers[0].lower())

    def test_identity_does_not_reach_json_tool_loop(self):
        with patch("backend.agent.agent_core.complete") as complete:
            with patch(
                "backend.agent.recipes.finish_answer", side_effect=lambda text: text
            ):
                events = list(DesktopAgent().run(_IDENTITY))
        complete.assert_not_called()
        self.assertIn("Keshav", _answers(events)[0])


if __name__ == "__main__":
    unittest.main()
