import unittest
from unittest.mock import patch

from backend.agent.agent_core import DesktopAgent
from backend.agent.live_fact_reply import (
    _NO_FACT,
    fetch_headlines,
    headlines_match,
    is_live_fact_query,
    is_office_query,
    iter_live_fact,
    office_query,
)
from backend.agent.need_web import is_identity_query
from backend.agent.recipes import match_recipe
from backend.agent.weather_reply import is_weather_query


class TestLiveFactDetect(unittest.TestCase):
    def test_news_and_office_match(self):
        self.assertTrue(is_live_fact_query("what is the latest news"))
        self.assertTrue(is_live_fact_query("who is the prime minister of Japan"))
        self.assertTrue(is_live_fact_query("who is the pm of india"))
        self.assertTrue(is_office_query("who is the president of France"))
        self.assertEqual(office_query("who is the prime minister of Japan"), "prime minister of Japan")

    def test_identity_and_weather_do_not_match(self):
        self.assertFalse(is_live_fact_query("so who are you?"))
        self.assertTrue(is_identity_query("so who are you?"))
        self.assertFalse(is_live_fact_query("what is the tempeerature in new delhi"))
        self.assertTrue(is_weather_query("what is the tempeerature in new delhi"))
        self.assertFalse(is_office_query("who are you"))

    def test_rss_titles_skip_generic_news_tokens(self):
        headlines = ["Storm hits the coast", "Election results in"]
        self.assertTrue(headlines_match(headlines, "latest news"))
        self.assertFalse(headlines_match(headlines, "latest news about tesla"))
        self.assertTrue(headlines_match(["Tesla unveils robotaxi"], "latest tesla news"))


class TestLiveFactFetch(unittest.TestCase):
    @patch("backend.agent.live_fact_reply.requests.get")
    def test_fetch_headlines_parses_rss_items(self, get):
        get.return_value.status_code = 200
        get.return_value.text = """
        <rss><channel>
          <title>BBC News</title>
          <item><title><![CDATA[Storm hits the coast]]></title></item>
          <item><title>Election night</title></item>
        </channel></rss>
        """
        get.return_value.raise_for_status = lambda: None
        self.assertEqual(
            fetch_headlines(),
            ["Storm hits the coast", "Election night"],
        )


class TestLiveFactRecipe(unittest.TestCase):
    @patch("backend.agent.live_fact_reply.finish_answer", side_effect=lambda text: text)
    @patch("backend.agent.live_fact_reply.browser_frame_event", return_value=None)
    @patch("backend.agent.live_fact_reply.dispatch", return_value="Opened bbc")
    @patch(
        "backend.agent.live_fact_reply.fetch_headlines",
        return_value=["Storm hits the coast", "Markets rally"],
    )
    def test_news_reply_from_rss_not_model(self, _headlines, dispatch, _frame, _finish):
        events = list(iter_live_fact("what is the latest news"))
        answers = [event["text"] for event in events if event.get("type") == "answer"]
        self.assertTrue(answers)
        self.assertIn("Storm hits the coast", answers[0])
        dispatch.assert_called()
        self.assertEqual(dispatch.call_args_list[0].args[0], "open_page")

    @patch("backend.agent.live_fact_reply.finish_answer", side_effect=lambda text: text)
    @patch("backend.agent.live_fact_reply.browser_frame_event", return_value=None)
    @patch("backend.agent.live_fact_reply.dispatch")
    @patch(
        "backend.agent.live_fact_reply.fetch_wikipedia_extract",
        return_value={
            "title": "Prime Minister of Japan",
            "extract": "The current prime minister of Japan is Shigeru Ishiba.",
            "url": "https://en.wikipedia.org/wiki/Prime_Minister_of_Japan",
        },
    )
    def test_office_reply_from_wikipedia_extract(self, _wiki, dispatch, _frame, _finish):
        dispatch.return_value = "Opened wikipedia"
        events = list(iter_live_fact("who is the prime minister of Japan"))
        answers = [event["text"] for event in events if event.get("type") == "answer"]
        self.assertTrue(answers)
        self.assertIn("Ishiba", answers[0])
        self.assertNotIn("zhihu", answers[0].lower())
        url = (dispatch.call_args_list[0].args[1] or {}).get("url") or ""
        self.assertIn("wikipedia.org", url)

    @patch("backend.agent.live_fact_reply.finish_answer", side_effect=lambda text: text)
    @patch("backend.agent.live_fact_reply.browser_frame_event", return_value=None)
    @patch("backend.agent.live_fact_reply.dispatch")
    @patch("backend.agent.live_fact_reply.fetch_headlines", return_value=["Storm hits the coast"])
    def test_off_topic_headlines_fail_honestly(self, _headlines, dispatch, _frame, _finish):
        dispatch.side_effect = lambda name, args=None, approved=False: (
            "Opened"
            if name == "open_page"
            else "Sponsored · Zhihu 知乎 recommended for you"
        )
        events = list(iter_live_fact("latest tesla news"))
        answers = [event["text"] for event in events if event.get("type") == "answer"]
        self.assertEqual(answers[0], _NO_FACT)

    @patch("backend.agent.agent_core.complete")
    @patch("backend.agent.live_fact_reply.finish_answer", side_effect=lambda text: text)
    @patch("backend.agent.live_fact_reply.browser_frame_event", return_value=None)
    @patch("backend.agent.live_fact_reply.dispatch", return_value="Opened")
    @patch(
        "backend.agent.live_fact_reply.fetch_headlines",
        return_value=["Storm hits the coast"],
    )
    def test_desktop_agent_registers_live_fact_recipe(
        self, _headlines, _dispatch, _frame, _finish, complete
    ):
        self.assertIsNotNone(match_recipe("what is the latest news"))
        self.assertIsNotNone(match_recipe("who is the prime minister of Japan"))
        events = list(DesktopAgent().run("what is the latest news"))
        complete.assert_not_called()
        self.assertEqual(events[0]["type"], "thought")
        answers = [event["text"] for event in events if event.get("type") == "answer"]
        self.assertIn("Storm hits the coast", answers[0])


if __name__ == "__main__":
    unittest.main()
