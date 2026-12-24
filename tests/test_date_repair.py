"""Answers and notes with a made-up date are repaired; <time> dates are kept by the reader."""

import unittest

from backend.agent.answer_repair import repair_answer
from backend.agent.grounded import answer_from_sources
from backend.agent.research_notes import take_notes
from backend.agent.source_book import SourceBook
from backend.web.html_text import extract_text, keep_time_text
from tests.fake_llm import ScriptedLLM, make_turn

PAGE = "Claude Opus 5.6 was released by Anthropic on December 21, 2026. Claude Haiku 5.5 came on 7 October 2026."
QUESTION = "when was claude opus 5.6 released"


class TestRepair(unittest.TestCase):
    def book(self):
        book = SourceBook()
        book.add("Claude", "https://en.wikipedia.org/wiki/Claude_(AI)", PAGE)
        return book

    def test_a_made_up_date_gets_a_second_try(self):
        llm = ScriptedLLM(["Opus 5.6 came on June 28, 2026 [1].", "Opus 5.6 came on December 21, 2026 [1]."])
        text = answer_from_sources(make_turn(llm, QUESTION), QUESTION, self.book(), "claude latest model")
        self.assertIn("December 21, 2026", text)
        self.assertIn("June 28, 2026", llm.prompts[1][-1]["content"])  # the warning names the bad date

    def test_a_date_that_stays_made_up_is_hidden(self):
        turn = make_turn(ScriptedLLM(["It came on June 28, 2026 [1]."]), QUESTION)
        text = repair_answer(turn, [], "It came on June 28, 2026 [1].", PAGE, QUESTION)
        self.assertIn("(date not found in the pages)", text)
        self.assertNotIn("June 28", text)

    def test_a_good_answer_is_left_alone(self):
        turn = make_turn(ScriptedLLM([]), QUESTION)
        self.assertEqual(repair_answer(turn, [], "Opus 5.6 came on 21 December 2026 [1].", PAGE, QUESTION), "Opus 5.6 came on 21 December 2026 [1].")


class TestNotes(unittest.TestCase):
    def test_a_note_with_a_date_that_is_not_in_the_page_is_dropped(self):
        book = SourceBook()
        book.add("Page", "https://example.com/a", PAGE * 3)
        reply = "- Opus 5.6 was released on June 28, 2026 by Anthropic.\n- Haiku 5.5 came on 7 October 2026 from Anthropic."
        notes = take_notes(make_turn(ScriptedLLM([reply]), "q"), "claude", "when", book, 1)
        self.assertEqual([n.fact for n in notes], ["Haiku 5.5 came on 7 October 2026 from Anthropic."])


class TestTimeTags(unittest.TestCase):
    HTML = '<p>Opus was released on <time dateTime="2026-12-21">December 21, 2026</time> and shown <time datetime="2026-12-20">3 days ago</time>.</p>'

    def test_time_tags_become_plain_text(self):
        self.assertEqual(keep_time_text(self.HTML), "<p>Opus was released on December 21, 2026 and shown 3 days ago (2026-12-20).</p>")

    def test_the_date_survives_the_article_extractor(self):
        page = "<html><body><main><h1>Releases</h1>" + self.HTML * 6 + "</main></body></html>"
        self.assertIn("December 21, 2026", extract_text(page))


if __name__ == "__main__":
    unittest.main()
