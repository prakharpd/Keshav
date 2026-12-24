""" "Who won the last ...?" Models of every size picked an old winner, so code finds the newest."""

import unittest
from unittest.mock import patch

from backend.tools import web_search
from backend.web.hit import Hit
from backend.web.reader import Page
from backend.web.winners import only_the_winner, winner_lines, with_year
from tests.fake_llm import make_turn

CRICKET = "who won the last cricket world cup"
PAGES = "[1] Finals\nEngland won the cricket world cup in 2019.\nAustralia won the 2023 cricket world cup."


def newest(question, pages):
    return winner_lines(question, pages, 2026).splitlines()[1]


class TestNewestWinner(unittest.TestCase):
    def test_the_newest_winner_comes_first(self):
        self.assertIn("Australia", newest(CRICKET, PAGES))

    def test_a_question_with_its_own_year_is_left_alone(self):
        self.assertEqual(winner_lines("who won the 2019 cricket world cup", PAGES, 2026), "")

    def test_a_list_title_names_nobody(self):
        pages = PAGES + "\nCricket World Cup winners 1975 to 2026"
        self.assertNotIn("1975", winner_lines(CRICKET, pages, 2026))

    def test_a_line_that_states_the_result_beats_one_beside_it(self):
        pages = ("[1] Final\nSpain entered the 2026 World Cup as a favourite to win.\n"
                 "Spain won the 2026 World Cup final against Argentina.")
        self.assertIn("against Argentina", newest("who won the last world cup", pages))

    def test_link_code_is_taken_out(self):
        pages = ("[1] F1\n| [2026](https://f1.example/2026) Title won by ![flag](https://f1.example/it.svg) "
                 "[Kimi](https://f1.example/k), F1 champion |")
        line = newest("who is the reigning f1 champion", pages)
        self.assertIn("Kimi", line)
        self.assertNotIn("http", line)


class TestQuestion(unittest.TestCase):
    def test_the_search_asks_for_this_year(self):
        question = "who won the last fifa world cup"
        self.assertEqual(with_year("last fifa world cup winner", question, 2026), "last fifa world cup winner 2026")
        self.assertEqual(with_year("fifa 2018 winner", question, 2026), "fifa 2018 winner")
        self.assertEqual(with_year("who won the war", "who won the war", 2026), "who won the war")

    def test_short_questions_only_need_the_winner(self):
        lines = winner_lines(CRICKET, PAGES, 2026)
        self.assertTrue(only_the_winner(CRICKET, lines))
        self.assertFalse(only_the_winner(CRICKET + " and by how much", lines))
        self.assertFalse(only_the_winner("who won the match yesterday", lines))
        self.assertFalse(only_the_winner(CRICKET, ""))


class TestWholeSearch(unittest.TestCase):
    def search(self, message):
        """(the words searched for, the text the model gets)."""
        hit = Hit("Cricket World Cup finals", "https://cricket.example/finals", "cricket world cup winners")
        page = Page(hit.url, hit.title, PAGES.split("\n", 1)[1] + "\nThe trophy weighs eleven kilos.", True)
        turn = make_turn(message=message)
        turn.today = "Thursday, 24 December 2026"
        with patch.object(web_search, "search", return_value=([hit], "")) as asked, \
                patch.object(web_search, "read_url", return_value=page):
            result = web_search.web_search({"input": "cricket world cup winner"}, turn)
        return asked.call_args.args[0], result.evidence

    def test_a_short_question_gets_only_the_results(self):
        query, evidence = self.search(CRICKET)
        self.assertTrue(query.endswith("2026"))
        self.assertIn("Australia won", evidence.splitlines()[1])
        self.assertNotIn("eleven kilos", evidence)

    def test_a_longer_question_keeps_the_page_and_ends_with_the_results(self):
        _query, evidence = self.search(CRICKET + " and how heavy is the trophy")
        self.assertIn("eleven kilos", evidence)
        self.assertGreater(evidence.index("Newest results"), evidence.index("eleven kilos"))


if __name__ == "__main__":
    unittest.main()
