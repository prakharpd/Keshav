import unittest
from unittest.mock import patch

from backend.agent.agent_core import DesktopAgent
from backend.agent.encyclopedia_reply import (
    _NO_PAGE,
    encyclopedia_topic,
    is_encyclopedia_query,
    iter_encyclopedia,
)
from backend.agent.live_fact_reply import is_live_fact_query
from backend.agent.recipes import match_recipe


class TestEncyclopediaDetect(unittest.TestCase):
    def test_tell_me_about_place(self):
        self.assertEqual(encyclopedia_topic("tell me about india"), "india")
        self.assertEqual(encyclopedia_topic("Tell me about Tokyo."), "Tokyo")
        self.assertTrue(is_encyclopedia_query("tell me about india"))
        self.assertTrue(is_encyclopedia_query("describe gravity"))

    def test_does_not_steal_news_or_poems(self):
        self.assertFalse(is_encyclopedia_query("tell me about the latest news"))
        self.assertTrue(is_live_fact_query("tell me about the latest news"))
        self.assertFalse(is_encyclopedia_query("write a poem about india"))
        self.assertFalse(is_encyclopedia_query("so who are you?"))
        self.assertFalse(is_encyclopedia_query("tell me about yourself"))


class TestEncyclopediaRecipe(unittest.TestCase):
    @patch("backend.agent.encyclopedia_reply.finish_answer", side_effect=lambda text: text)
    @patch(
        "backend.agent.encyclopedia_reply.fetch_wikipedia_extract",
        return_value={
            "title": "India",
            "extract": (
                "India, officially the Republic of India, is a country in South Asia. "
                "It is the seventh-largest country by area."
            ),
            "url": "https://en.wikipedia.org/wiki/India",
        },
    )
    @patch("backend.agent.encyclopedia_reply._open_page")
    def test_reply_from_wikipedia_not_a_refusal(self, open_page, _wiki, _finish):
        open_page.return_value = iter(
            [
                {"type": "tool_call", "name": "open_page", "args": {"url": "https://en.wikipedia.org/wiki/India"}},
                {"type": "tool_result", "name": "open_page", "result": "Opened"},
            ]
        )
        events = list(iter_encyclopedia("tell me about india"))
        answers = [event["text"] for event in events if event.get("type") == "answer"]
        self.assertTrue(answers)
        self.assertIn("South Asia", answers[0])
        self.assertNotIn("cannot provide", answers[0].lower())
        self.assertNotIn("do not have access", answers[0].lower())

    @patch("backend.agent.encyclopedia_reply.finish_answer", side_effect=lambda text: text)
    @patch("backend.agent.encyclopedia_reply.fetch_wikipedia_extract", return_value=None)
    def test_honest_failure_not_bing(self, _wiki, _finish):
        events = list(iter_encyclopedia("tell me about india"))
        answers = [event["text"] for event in events if event.get("type") == "answer"]
        self.assertEqual(answers[0], _NO_PAGE)

    @patch("backend.agent.agent_core.complete")
    @patch("backend.agent.encyclopedia_reply.finish_answer", side_effect=lambda text: text)
    @patch("backend.agent.encyclopedia_reply._open_page", return_value=iter(()))
    @patch(
        "backend.agent.encyclopedia_reply.fetch_wikipedia_extract",
        return_value={
            "title": "India",
            "extract": "India is a country in South Asia.",
            "url": "https://en.wikipedia.org/wiki/India",
        },
    )
    def test_desktop_agent_short_circuits(self, _wiki, _open, _finish, complete):
        self.assertIsNotNone(match_recipe("tell me about india"))
        events = list(DesktopAgent().run("tell me about india"))
        complete.assert_not_called()
        answers = [event["text"] for event in events if event.get("type") == "answer"]
        self.assertIn("South Asia", answers[0])


if __name__ == "__main__":
    unittest.main()
