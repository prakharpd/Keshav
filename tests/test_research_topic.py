"""A long request becomes a short subject, and good pages are not dropped as off-topic."""

import unittest

from backend.agent.research_gate import is_about
from backend.agent.research_topic import short_topic
from tests.fake_llm import ScriptedLLM, make_turn


class TestTopicWithManyWords(unittest.TestCase):
    """The same bug report: good pages were dropped as 'not about' a long topic."""

    TOPIC = "Attack on Titan psychological analysis"
    GOOD = "The Attack on Titan story is a study of trauma. The psychology of Eren shows trauma. Titan fans analyze it. The analysis of Eren is deep." * 3

    def test_a_page_about_the_series_and_its_psychology_counts(self):
        self.assertTrue(is_about(self.TOPIC, "Behind the Walls: a deep dive", self.GOOD))

    def test_a_page_about_another_manga_is_not_about_this_one(self):
        page = "Akira is a manga. The manga is about a big attack on Neo Tokyo. A manga with a big attack. " * 4
        self.assertFalse(is_about("the manga Attack on Titan", "Akira (manga)", page))

    def test_a_page_about_garbage_is_not_about_solid_state_batteries(self):
        page = "Solid waste. The state of the solid waste is bad. Solid state of matter. " * 6 + "One battery."
        self.assertFalse(is_about("solid state batteries", "Garbage", page))

    def test_a_page_that_only_says_attack_once_does_not(self):
        self.assertFalse(is_about(self.TOPIC, "Cooking", "Heart attack risk. A titan crane lifts steel. " + "Pasta recipes. " * 50))


class TestShortTopic(unittest.TestCase):
    MESSAGE = "In terms of human psychology anaylze the manga namely Attack on Titan"

    def topic(self, reply):
        llm = ScriptedLLM([reply])
        return short_topic(make_turn(llm, self.MESSAGE), self.MESSAGE), llm

    def test_a_short_message_is_the_topic_and_the_model_is_not_asked(self):
        llm = ScriptedLLM([])
        self.assertEqual(short_topic(make_turn(llm, "krishna"), "solid state batteries"), "solid state batteries")
        self.assertEqual(llm.prompts, [])

    def test_a_long_request_becomes_a_short_subject(self):
        self.assertEqual(self.topic({"topic": "human psychology of Attack on Titan"})[0], "human psychology of Attack on Titan")

    def test_order_words_are_removed_from_the_subject(self):
        self.assertEqual(self.topic({"topic": "analyze the manga namely Attack on Titan"})[0], "the manga Attack on Titan")

    def test_a_subject_that_drops_the_name_is_not_accepted(self):
        self.assertEqual(self.topic({"topic": "human psychology"})[0], self.MESSAGE)

    def test_a_name_right_after_a_lowercase_first_word_is_kept_too(self):
        message = "explain deeply the story of Attack on Titan and its themes"
        turn = make_turn(ScriptedLLM([{"topic": "story themes"}]), message)
        self.assertEqual(short_topic(turn, message), message)

    def test_a_subject_the_user_never_wrote_is_not_accepted(self):
        self.assertEqual(self.topic({"topic": "Roman empire economics"})[0], self.MESSAGE)

    def test_a_broken_reply_keeps_the_message(self):
        self.assertEqual(self.topic("not json")[0], self.MESSAGE)


if __name__ == "__main__":
    unittest.main()
