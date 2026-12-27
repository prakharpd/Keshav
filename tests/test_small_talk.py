"""Hello, thanks and goodbye are answered by code. A short message the model refuses gets another try."""

import unittest

from backend.agent.gate import offered
from backend.agent.small_talk import small_talk_reply
from tests.fake_llm import FakeLLM, make_turn, pick
from tests.test_messages import Chat

ASK = "What can I do for you?"


class TestByCode(unittest.TestCase):
    def test_stretched_greetings_are_answered(self):
        for message in ("yooooooooooo", "yo", "heyyyyy", "hellooooo", "hii there", "hola!", "good morning!!",
                        "yo what's up", "sup bro", "wassup", "namasteee"):
            self.assertTrue(small_talk_reply(message).endswith(ASK), message)

    def test_the_greeting_comes_back_the_way_it_was_said(self):
        self.assertEqual(small_talk_reply("yoooooo"), f"Yo! {ASK}")
        self.assertEqual(small_talk_reply("namasteee"), f"Namaste! {ASK}")
        self.assertEqual(small_talk_reply("Good morning!!"), f"Good morning! {ASK}")

    def test_how_are_you(self):
        self.assertEqual(small_talk_reply("how are you?"), f"I'm doing well, thanks. {ASK}")
        self.assertEqual(small_talk_reply("hey, how are you doing"), f"Hey! I'm doing well, thanks. {ASK}")

    def test_thanks_and_goodbye(self):
        for message in ("thanks!", "thankssss bro", "thank you so much"):
            self.assertIn("You're welcome", small_talk_reply(message))
        for message in ("bye", "byeee", "see you soon", "goodbye bro"):
            self.assertIn("Bye", small_talk_reply(message))
        self.assertEqual(small_talk_reply("good night"), "Good night!")

    def test_a_real_request_is_never_taken_for_small_talk(self):
        for message in ("hi, what is the weather in delhi", "hello world program in python", "yo mama joke",
                        "thank you for the file, now delete it", "see the file", "bye bye bro and save notes",
                        "you", "so much", "bro", "", "?"):
            self.assertEqual(small_talk_reply(message), "", message)


class TestNoTools(unittest.TestCase):
    def test_filler_words_never_start_a_search(self):
        for message in ("hmm ok", "ok cool thanks", "nice, great"):
            self.assertEqual([tool.name for tool in offered(make_turn(message=message))], ["reply"], message)

    def test_a_request_after_ok_still_gets_tools(self):
        self.assertIn("web_search", [tool.name for tool in offered(make_turn(message="ok who won the cup"))])


class TestInTheChat(Chat):
    def test_a_greeting_never_reaches_the_model(self):
        self.assertEqual(self.say("yooooooooooo"), f"Yo! {ASK}")  # a model here would be an error

    def test_a_greeting_after_a_long_chat_is_still_fine(self):
        self.say("hello there", None)
        self.assertEqual(self.say("heyyyy"), f"Hey! {ASK}")


class TestRefusedChatter(Chat):
    def test_a_short_message_that_is_refused_gets_one_more_try(self):
        llm = FakeLLM([pick("reply")], ["I'm sorry, but I can't assist with that.", "Hey! What's up?"])
        self.assertEqual(self.say("yoooo bruuuh", llm), "Hey! What's up?")
        self.assertIn("never say you cannot help", llm.seen[-1][0]["content"].lower())
        self.assertIn("friendly small talk", llm.seen[-1][-1]["content"])

    def test_a_good_answer_is_asked_for_once(self):
        llm = FakeLLM([pick("reply")], ["Lol, you're funny!"])  # a second write would fail the test
        self.assertEqual(self.say("lol that is funny", llm), "Lol, you're funny!")

    def test_a_long_message_is_not_asked_again(self):
        llm = FakeLLM([pick("reply")], ["I'm sorry, but I can't help with that."])
        self.assertIn("can't help", self.say("please explain why the sky looks blue at noon today", llm))


if __name__ == "__main__":
    unittest.main()
