"""For "the latest ..." questions, code sorts the dated lines so a small model need not."""

import unittest

from backend.agent.current_facts import asks_for_latest, newest_dated_lines, picked_older
from backend.agent.grounded import answer_from_sources
from backend.agent.source_book import SourceBook
from tests.fake_llm import ScriptedLLM, make_turn

TODAY = "Wednesday, 23 December 2026"
EVIDENCE = (
    "[1] Release list (example.com)\n"
    "Gemini 3.1 Flash-Lite was made generally available by Google on February 19, 2026.\n"
    "Gemini Nano Banana 3 was released by Google on December 8, 2026.\n"
    "DeepSeek V4 was released by DeepSeek on December 22, 2026.\n"
    "[2] News (example.org)\n"
    "Google plans Gemini Ultra 4 for release on January 15, 2027.\n"
)
QUESTION = "what is the latest model released by google gemini"


class TestAsksForLatest(unittest.TestCase):
    def test_latest_questions(self):
        self.assertTrue(asks_for_latest(QUESTION))
        self.assertTrue(asks_for_latest("newest iphone"))

    def test_other_questions_are_left_alone(self):
        self.assertFalse(asks_for_latest("who is the current prime minister of india"))
        self.assertFalse(asks_for_latest("when was the eiffel tower built"))


class TestNewestLines(unittest.TestCase):
    def test_lines_about_the_subject_come_newest_first(self):
        found = newest_dated_lines(EVIDENCE, QUESTION, TODAY)
        self.assertIn("Nano Banana 3", found[0][1])
        self.assertIn("Flash-Lite", found[1][1])
        self.assertEqual(found[0][2], "December 8, 2026")

    def test_a_newer_line_about_something_else_is_left_out(self):
        self.assertNotIn("DeepSeek", str(newest_dated_lines(EVIDENCE, QUESTION, TODAY)))

    def test_dates_after_today_are_left_out(self):
        self.assertNotIn("Ultra 4", str(newest_dated_lines(EVIDENCE, QUESTION, TODAY)))

    def test_every_line_keeps_its_source_number(self):
        self.assertTrue(newest_dated_lines(EVIDENCE, QUESTION, TODAY)[0][1].startswith("- [1]"))


class TestOtherLayouts(unittest.TestCase):
    ASK = "what is the latest model released by claude"

    def test_an_infobox_with_the_names_and_dates_in_one_line(self):
        line = "Stable release | Claude Fable 5.2 November 9, 2026 Claude Opus 5.6 December 21, 2026 Claude Haiku 5.5 October 7, 2026 | Platform"
        found = newest_dated_lines("[1] Claude (en.wikipedia.org)\n" + line, self.ASK, TODAY)
        self.assertEqual(found[0][2], "December 21, 2026")
        self.assertIn("Opus 5.6", found[0][1])
        self.assertNotIn("Fable", found[0][1])

    def test_a_date_about_the_page_is_not_a_release_date(self):
        text = '[1] Claude (en.wikipedia.org)\nAxios on Claude news. Retrieved 2026-12-22.\nClaude Opus 5.6 came on December 21, 2026.'
        found = newest_dated_lines(text, self.ASK, TODAY)
        self.assertEqual([f[2] for f in found], ["December 21, 2026"])

    def test_a_timeline_that_starts_each_line_with_the_date(self):
        text = "[1] News (example.com)\nDecember 21, 2026: Anthropic releases Claude Opus 5.6\nNovember 9, 2026: Anthropic releases Claude Fable 5.2"
        found = newest_dated_lines(text, self.ASK, TODAY)
        self.assertIn("Opus 5.6", found[0][1])
        self.assertEqual(found[0][2], "December 21, 2026")


class TestOlderPick(unittest.TestCase):
    PAGE = "Claude Fable 5.2 was released on November 9, 2026. Claude Opus 5.6 was released on December 21, 2026."

    def test_an_answer_with_an_older_date_is_noticed(self):
        self.assertTrue(picked_older("Claude Fable 5.2, November 9, 2026.", (2026, 12, 21)))
        self.assertFalse(picked_older("Claude Opus 5.6, 21 December 2026.", (2026, 12, 21)))
        self.assertFalse(picked_older("Claude Opus 5.6.", (2026, 12, 21)))

    def test_a_model_that_picks_the_older_item_gets_only_the_newest_lines(self):
        book = SourceBook()
        book.add("Claude", "https://en.wikipedia.org/wiki/Claude", self.PAGE)
        ask = "what is the latest model released by claude"
        llm = ScriptedLLM(["Claude Fable 5.2 came on November 9, 2026.", "Claude Opus 5.6 came on December 21, 2026 [1]."])
        text = answer_from_sources(make_turn(llm, ask, today=TODAY), ask, book, "claude latest model")
        self.assertIn("Opus 5.6", text)
        self.assertNotIn("Fable", llm.prompts[1][-1]["content"])  # the second try saw only the newest lines


class TestTheModelSeesThem(unittest.TestCase):
    def test_the_newest_lines_are_put_in_front_of_the_evidence(self):
        book = SourceBook()
        book.add("Release list", "https://example.com/a", EVIDENCE.split("\n", 1)[1].split("[2]")[0] * 2)
        llm = ScriptedLLM(["Gemini Nano Banana 3 came on December 8, 2026 [1]."])
        answer_from_sources(make_turn(llm, QUESTION, today=TODAY), QUESTION, book, "gemini latest model")
        prompt = llm.prompts[0][-1]["content"]
        self.assertIn("Newest dated lines", prompt)
        self.assertIn("newest date found for this subject is December 8, 2026", prompt)
        self.assertLess(prompt.index("Nano Banana 3"), prompt.index("Flash-Lite"))


if __name__ == "__main__":
    unittest.main()
