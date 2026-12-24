"""Which tools the model may choose from, for different messages."""

import unittest

from backend.agent.gate import offered
from backend.agent.session import Session
from backend.tools.base import Result
from tests.fake_llm import FakeLLM, make_turn


def names(message, session=None, tier="small"):
    return [tool.name for tool in offered(make_turn(FakeLLM(tier=tier), message, session))]


class TestGate(unittest.TestCase):
    def test_small_talk_can_be_answered_directly(self):
        found = names("hi there")
        self.assertEqual(found[0], "reply")
        self.assertNotIn("write_file", found)

    def test_facts_that_change_must_be_looked_up(self):
        self.assertNotIn("reply", names("who is the current prime minister of japan"))

    def test_a_weather_question_offers_only_the_weather(self):
        self.assertEqual(names("what is the weather in Delhi"), ["weather"])

    def test_a_poem_about_the_weather_is_just_writing(self):
        self.assertIn("reply", names("write a poem about the weather in June"))

    def test_a_price_in_a_named_shop_offers_only_the_shop(self):
        self.assertEqual(names("price of iphone 16 on amazon"), ["shop_price"])

    def test_the_next_shop_alone_still_means_prices(self):
        session = Session(path=None)
        session.add("price of iphone 16 on amazon", "Lowest prices ...")
        self.assertEqual(names("what about flipkart", session), ["shop_price"])

    def test_a_follow_up_after_a_search_is_looked_up(self):
        session = Session(path=None)
        session.add("who runs Japan", "Sanae Takaichi.", listed=[("Page", "https://a.example")])
        self.assertNotIn("reply", names("and who held the job before them?", session))

    def test_a_question_about_the_chat_is_not_looked_up(self):
        session = Session(path=None)
        session.add("who runs Japan", "Sanae Takaichi.", listed=[("Page", "https://a.example")])
        self.assertIn("reply", names("what did you just say about her?", session))

    def test_saving_waits_until_the_finding_is_done(self):
        self.assertNotIn("write_file", names("search the news and save it to news.txt"))

    def test_a_small_model_does_not_get_the_same_tool_twice(self):
        turn = make_turn(FakeLLM(), "tell me about volcanoes")
        turn.steps.append(("web_search", {}, Result("done")))
        self.assertNotIn("web_search", [tool.name for tool in offered(turn)])

    def test_a_large_model_is_trusted_with_more(self):
        found = names("who is the current prime minister of japan and how is the weather", tier="large")
        self.assertIn("calculate", found)
        self.assertIn("web_search", found)


if __name__ == "__main__":
    unittest.main()
