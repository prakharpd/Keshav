import unittest

from backend.agent.answer_check import unknown_names, without_sentences_with
from backend.agent.grounded import answer_from_sources
from backend.agent.source_book import SourceBook
from tests.fake_llm import ScriptedLLM, make_turn

PAGE = "Sanae Takaichi succeeded Shigeru Ishiba as prime minister on 21 October 2025."


class TestUnknownNames(unittest.TestCase):
    def test_names_from_the_page_are_fine(self):
        self.assertEqual(unknown_names("Sanae Takaichi is the prime minister.", PAGE), [])

    def test_a_name_that_is_in_no_page_is_found(self):
        self.assertEqual(unknown_names("The prime minister is Yoshihiko Anpo.", PAGE), ["Anpo", "Yoshihiko"])

    def test_names_from_the_question_are_fine(self):
        self.assertEqual(unknown_names("Japan has a prime minister.", PAGE, "who runs Japan"), [])

    def test_months_and_sentence_starters_are_not_names(self):
        self.assertEqual(unknown_names("Today, in October, they met on Tuesday.", PAGE), [])

    def test_when_the_direct_answer_is_cut_nothing_is_left(self):
        self.assertEqual(without_sentences_with("It is Yoshihiko Anpo. He began in 1947.", ["Anpo"]), "")

    def test_sentences_with_unknown_names_are_cut(self):
        text = "The office is old. The holder is Yoshihiko Anpo. It began in 1947."
        self.assertEqual(without_sentences_with(text, ["Anpo"]), "The office is old. It began in 1947.")


class TestAnswerFromSources(unittest.TestCase):
    def make_book(self):
        book = SourceBook()
        book.add("Prime Minister of Japan", "https://en.wikipedia.org/wiki/Prime_Minister_of_Japan", PAGE)
        return book

    def test_an_invented_name_gets_one_second_try(self):
        llm = ScriptedLLM(["The prime minister is Yoshihiko Anpo [1].", "Sanae Takaichi is the prime minister [1]."])
        text = answer_from_sources(make_turn(llm, "who is the prime minister of japan"), "who is the prime minister of japan", self.make_book(), "japan prime minister")
        self.assertIn("Takaichi", text)
        self.assertEqual(len(llm.prompts), 2)

    def test_a_name_that_stays_invented_is_cut(self):
        llm = ScriptedLLM(["The prime minister is Yoshihiko Anpo [1].", "It is Yoshihiko Anpo [1]."])
        text = answer_from_sources(make_turn(llm, "who is the prime minister of japan"), "who is the prime minister of japan", self.make_book(), "japan prime minister")
        self.assertNotIn("Anpo", text)


if __name__ == "__main__":
    unittest.main()
