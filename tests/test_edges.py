"""Odd messages, other languages, and answers a small model gets wrong on its own."""

import unittest
from unittest.mock import patch

from backend import config
from backend.agent import loop
from backend.agent.date_check import drop_dates, unsupported_dates
from backend.agent.gate import offered
from backend.agent.language import in_english, is_foreign
from backend.agent.quick import quick_reply
from backend.agent.session import Session
from backend.agent.writer import evidence_of
from backend.tools.base import Result
from backend.tools.file_changes import edit_file, write_file
from backend.tools.lines import nth_line
from backend.web.shop_pick import closest, matches
from backend.web.engine_other import from_ddgs
from backend.web.news_query import news_topic
from tests.fake_llm import FakeLLM, make_turn


class TestMessages(unittest.TestCase):
    def test_nothing_to_do_needs_no_model(self):
        self.assertIn("No problem", quick_reply("nvm"))
        self.assertTrue(quick_reply("?") and quick_reply("tell me"))
        self.assertEqual(quick_reply("tell me a joke"), "")

    def test_small_talk_offers_no_tools(self):
        self.assertEqual([tool.name for tool in offered(make_turn(message="thanks!"))], ["reply"])

    def test_other_languages_are_noticed(self):
        for message in ("bharat ke pradhan mantri kaun hai", "भारत की राजधानी क्या है", "¿quién es el presidente?"):
            self.assertTrue(is_foreign(message), message)
        for message in ("what is the weather in Delhi", "create a file das.txt for me", "hi"):
            self.assertFalse(is_foreign(message), message)

    def test_a_failed_translation_keeps_the_message(self):
        self.assertEqual(in_english(FakeLLM([{}]), "kya hai"), "kya hai")

    def test_announced_recently_is_news(self):
        self.assertEqual(news_topic("openai recent announcements", "what did openai announce recently?"), "openai")


class TestFiles(unittest.TestCase):
    def setUp(self):
        write_file({"path": "ideas.txt", "content": "1. a farm app\n2. a shop\n3. a game"}, make_turn(message="make ideas.txt"))

    def test_delete_the_second_one_needs_no_model(self):
        session = Session(path=None)
        session.add("make ideas.txt", "Created ideas.txt", files=["ideas.txt"])
        list(loop.run(make_turn(FakeLLM(), "delete the second one from the file", session)))
        self.assertEqual((config.WORKSPACE / "ideas.txt").read_text(), "1. a farm app\n2. a game\n")

    def test_a_wrong_guess_never_says_updated(self):
        args = {"path": "ideas.txt", "how": "remove", "old": "ideas.txt", "text": "bread"}
        self.assertFalse(edit_file(args, make_turn(message="remove bread from ideas.txt")).ok)

    def test_one_piece_of_a_line(self):
        write_file({"path": "ideas.txt", "content": "milk, eggs, bread"}, make_turn(message="make ideas.txt"))
        edit_file({"path": "ideas.txt", "how": "remove", "old": "eggs", "text": ""}, make_turn(message="remove eggs from ideas.txt"))
        self.assertEqual((config.WORKSPACE / "ideas.txt").read_text(), "milk, bread\n")
        self.assertEqual(nth_line("delete the second one", "milk, eggs, bread\n"), "eggs")


class TestAnswers(unittest.TestCase):
    def test_a_made_up_date_goes_quietly(self):
        text = "Acme released the Rocket on June 28, 2026."
        self.assertEqual(drop_dates(text, unsupported_dates(text, "Acme released the Rocket.")), "Acme released the Rocket.")

    def test_many_pages_still_fit(self):
        turn = make_turn()
        turn.steps = [("read_page", {}, Result("ok", evidence="word " * 1000)) for _ in range(9)]
        self.assertLess(len(evidence_of(turn)), turn.limits.num_ctx * 3)


class TestShop(unittest.TestCase):
    def test_a_bigger_version_is_another_product_but_the_closest_one(self):
        plus, newer = {"title": "Apple iPhone 16 Plus 128 GB"}, {"title": "Apple iPhone 17 256 GB"}
        self.assertFalse(matches("iphone 16", plus["title"]))
        self.assertTrue(matches("iphone 16", "Apple iPhone 16 (Black, 128 GB)"))
        self.assertEqual(closest("iphone 16", [newer, plus])[0], plus)


class TestSearch(unittest.TestCase):
    def test_links_that_lead_nowhere_are_not_results(self):
        bad = [{"title": f"t{i}", "href": f"/go/v1/{i}", "body": ""} for i in range(9)]
        good = [{"title": f"t{i}", "href": f"https://site{i}.example/", "body": ""} for i in range(3)]
        with patch("ddgs.DDGS") as engine:
            engine.return_value.text.side_effect = [bad, good]
            self.assertEqual(len(from_ddgs("anything")), 3)


if __name__ == "__main__":
    unittest.main()
