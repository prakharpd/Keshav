"""Code that checks and tidies what a model wrote."""

import unittest

from backend.agent.citations import cleaned
from backend.agent.name_check import unknown_names, without_sentences_with
from backend.agent.obvious import PURE_SUM
from backend.llm.think import parse_json, strip_think
from backend.tools.calculator import calculate
from backend.web.age import age_answer
from tests.fake_llm import make_turn

PAGE = "Sanae Takaichi succeeded Shigeru Ishiba as prime minister on 21 October 2025."
TABLE = "Here it is.\n\n| Aspect | Python |\n|---|---|\n| Learning Curve | Easy |\n\nI would pick Python. It beats Zed."


class TestNames(unittest.TestCase):
    def test_a_made_up_name_is_found(self):
        self.assertEqual(unknown_names("The holder is Yoshihiko Anpo.", PAGE), ["Anpo", "Yoshihiko"])

    def test_names_from_the_page_are_fine(self):
        self.assertEqual(unknown_names("Today it is Sanae Takaichi.", PAGE), [])

    def test_tables_are_left_alone_and_keep_their_lines(self):
        self.assertEqual(unknown_names(TABLE, "python easy"), ["Zed"])
        self.assertEqual(without_sentences_with(TABLE, ["Zed"]), TABLE.replace(" It beats Zed.", ""))

    def test_nothing_is_left_when_the_direct_answer_is_cut(self):
        self.assertEqual(without_sentences_with("It is Anpo. He is old.", ["Anpo"]), "")


class TestTidying(unittest.TestCase):
    def test_copied_headings_and_wrong_numbers_go(self):
        turn = make_turn()
        turn.add_source("Page", "https://a.example")
        text = "[1] Page - Site (a.example)\nDirect answer: Sanae [1] [7]."
        self.assertEqual(cleaned(turn, text), "Sanae [1].")

    def test_think_blocks_and_switches_go_but_addresses_stay(self):
        self.assertEqual(strip_think("<think>hm</think>flipkart /no_think"), "flipkart")
        self.assertEqual(strip_think("see a.com/think"), "see a.com/think")
        self.assertEqual(parse_json('Sure: ```json\n{"a": 1}\n```'), {"a": 1})


class TestDoneByCode(unittest.TestCase):
    def test_sums(self):
        self.assertEqual(PURE_SUM.match("what is 15% of 240?").group(1), "15% of 240")
        self.assertIsNone(PURE_SUM.match("suggest 2-3 books"))
        self.assertIn("**36**", calculate({"input": "15% of 240"}, None).reply)

    def test_ages_only_when_the_full_name_stands_by_the_birth_date(self):
        text = "[1] Sanae Takaichi\nSanae Takaichi (born 7 March 1961) is a politician."
        answer, number = age_answer("how old are they", "How old is Sanae Takaichi?", text)
        self.assertIn("born on 7 March 1961", answer)
        self.assertEqual(number, 1)
        self.assertEqual(age_answer("how old is Japan's leader", "how old is the leader of Japan", text), ("", 0))


if __name__ == "__main__":
    unittest.main()
