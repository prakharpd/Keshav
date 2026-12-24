"""A message from the way in to the answer: commands, other languages, tidy answers."""

import unittest
from unittest.mock import patch

from backend.agent import assistant, memory
from backend.agent.citations import cleaned
from backend.agent.session import Session
from backend.tools.base import Result, Tool
from backend.tools.places import pointed_at
from tests.fake_llm import FakeLLM, make_turn, pick

HINDI = "bharat ke pradhan mantri kaun hai"


class Chat(unittest.TestCase):
    def setUp(self):
        memory.FILE.unlink(missing_ok=True)
        change = patch.object(assistant, "session", Session(path=None))
        change.start()
        self.addCleanup(change.stop)

    def say(self, message, llm=None, mode=""):
        """The answer. Without a model, asking one is an error, so code must have done it alone."""
        with patch.object(assistant, "get_llm", side_effect=[llm] * 9 if llm else AssertionError("asked a model")):
            self.events = list(assistant.handle(message, mode))
        return next(event["text"] for event in reversed(self.events) if event["type"] in ("answer", "error"))


class TestCommands(Chat):
    def test_remember_list_and_forget(self):
        self.say("/remember I live in Pune")
        self.say("/remember I like tea")
        self.assertIn("1. I live in Pune\n2. I like tea", self.say("/memory"))
        self.assertIn("Forgot: I live in Pune", self.say("/forget 1"))
        self.assertIn("no fact with that number", self.say("/forget 9"))
        self.assertEqual(memory.facts(), ["I like tea"])

    def test_remembered_facts_reach_the_model(self):
        self.say("/remember I live in Pune")
        llm = FakeLLM(writes=["Hello!"])
        self.say("hello", llm)
        self.assertIn("I live in Pune", llm.seen[0][0]["content"])

    def test_lists_and_unknown_commands(self):
        self.assertIn("/compare", self.say("/skills"))
        self.assertIn("search_site", self.say("/tools"))
        self.assertIn("**Commands**", self.say("/what"))

    def test_new_and_retry(self):
        self.say("hello", FakeLLM(writes=["One"]))
        self.assertEqual(self.say("/retry", FakeLLM(writes=["Two"])), "Two")
        self.assertEqual([turn["reply"] for turn in assistant.session.turns], ["Two"])
        self.say("/new")
        self.assertEqual(self.say("/undo"), "There is nothing to undo.")
        self.assertEqual(self.say("/retry"), "There is nothing to retry.")


class TestLanguages(Chat):
    def answer_in_hindi(self, tier):
        search = Tool("web_search", "search", lambda args, turn: Result("ok", evidence="[1] Modi is the prime minister."))
        llm = FakeLLM([{"english": "Who is the prime minister of India?"}, pick("web_search")], ["Modi"], tier)
        if tier == "large":
            llm.choices.append(pick("reply"))
        with patch("backend.agent.gate.all_tools", return_value=[search]):
            self.say(HINDI, llm)
        return llm.seen[-1]

    def test_it_is_put_into_english_first(self):
        asked = self.answer_in_hindi("small")
        self.assertIn("Who is the prime minister of India?", asked[-1]["content"])
        self.assertEqual(self.events[0]["text"], "In English: Who is the prime minister of India?")

    def test_only_bigger_models_answer_in_that_language(self):
        self.assertNotIn(HINDI, self.answer_in_hindi("small")[0]["content"])
        for tier in ("medium", "large"):
            self.assertIn(f"same language and letters as this message: {HINDI}", self.answer_in_hindi(tier)[0]["content"])


class TestSmallThings(Chat):
    def test_never_mind_needs_no_model(self):
        self.assertIn("No problem", self.say("nvm"))

    def test_which_one_is_meant(self):
        for words, item in (("open the second one", "b"), ("delete item 3", "c"), ("the last link", "c"), ("#1", "a"),
                            ("open number 9", None), ("open it", None)):
            self.assertEqual(pointed_at(words, ["a", "b", "c"]), item, words)

    def test_a_models_own_source_line_goes(self):
        turn = make_turn()
        turn.add_source("Wiki", "https://a.example")
        self.assertEqual(cleaned(turn, "It was Ishiba [1]. Source: [1] Wiki page"), "It was Ishiba [1].")

    def test_a_failed_try_is_not_shown_when_the_next_one_worked(self):
        results = [Result("no", ok=False, reply="I could not get it."), Result("ok", reply="Here it is.")]
        tool = Tool("find_images", "pictures", lambda args, turn: results.pop(0))
        with patch("backend.agent.gate.all_tools", return_value=[tool]):
            said = self.say("show me a picture of a cat", FakeLLM([pick("find_images", text="cat"), pick("find_images", text="cats")]))
        self.assertEqual(said, "Here it is.")


if __name__ == "__main__":
    unittest.main()
