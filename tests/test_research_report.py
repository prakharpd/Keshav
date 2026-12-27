"""Every page read is asked several questions, and the report says only what the pages said."""

import unittest

from backend.research.book import Book
from backend.research.check import find_conflicts, merge_facts
from backend.research.notes import Note, on_the_page
from backend.research.report import assemble, details
from backend.research.study import questions_for, second_look, study_page
from tests.fake_llm import FakeLLM, make_turn

QUESTIONS = ["q1", "q2", "q3", "q4", "q5"]
FACT = "Krishna was born in the city of Mathura"
# the two numbers belong to different things, far apart on the page
PAGE = ("Krishna was born in Mathura to Devaki and Vasudeva. He grew up in Gokul. Many stories tell of him. "
        "People sing about them. Kali Yuga began in 3102 BCE with his departure from the world.")


def book_of(count):
    book = Book()
    for number in range(count):
        book.add(f"page {number}", f"https://site{number}.example/k", f"{FACT}. " * 3)
    return book


class TestStudy(unittest.TestCase):
    def test_each_page_is_asked_three_questions_and_each_question_gets_pages(self):
        asked = [questions_for(number, QUESTIONS) for number in range(1, 11)]
        self.assertTrue(all(len(set(three)) == 3 for three in asked))
        self.assertEqual({question for three in asked for question in three}, set(QUESTIONS))

    def test_thin_questions_go_to_the_other_pages_and_nothing_is_asked_twice(self):
        llm, asked, book = FakeLLM(writes=["NONE"] * 40), set(), book_of(3)
        turn = make_turn(llm)
        for number in (1, 2, 3):
            study_page(turn, "Krishna", QUESTIONS, book, number, asked)
        list(second_look(turn, "Krishna", QUESTIONS, book, [], asked))
        self.assertGreater(len(asked), 9)
        self.assertEqual(len(llm.seen), len(asked))


class TestOnlyWhatPagesSay(unittest.TestCase):
    def test_a_number_about_something_else_is_not_borrowed(self):
        self.assertTrue(on_the_page("Kali Yuga began in 3102 BCE with his departure", PAGE))
        self.assertFalse(on_the_page("Krishna was born in Mathura in 3102 BCE", PAGE))

    def test_a_page_without_the_number_does_not_confirm_it(self):
        notes = [Note(1, "q1", "Krishna was born in a prison cell in Mathura in 3228 BCE"),
                 Note(2, "q1", "Krishna was born in a prison cell in Mathura")]
        groups = merge_facts(notes, book_of(2), "Krishna")
        self.assertEqual([sites for _cites, _fact, sites in groups], [1, 1])


    def test_two_birth_years_are_shown_as_a_disagreement(self):
        notes = [Note(1, "q1", "Sri Krishna was born in Mathura in 3228 BCE"),
                 Note(2, "q1", "Krishna was born around 3200 BCE during the Dvapara Yuga")]
        self.assertEqual(len(find_conflicts(notes, book_of(2), "History of Bhagwan Krishna")), 1)

    def test_facts_about_a_book_are_not_facts_about_the_subject(self):
        page = "The Princeton Legacy Library published the Sur Sagar in 1983. The author traces the butter thief."
        llm = FakeLLM(writes=["- The Princeton Legacy Library published the Sur Sagar in 1983\n"
                              "- The author traces the butter thief"])
        book = Book()
        book.add("a book", "https://doi.org/10/x", page)
        self.assertEqual(study_page(make_turn(llm), "Krishna", ["q1"], book, 1, set()), [])


class TestReport(unittest.TestCase):
    def test_a_fact_is_said_once_and_gets_every_source(self):
        notes = [Note(1, "q1", "Krishna was born in a prison cell in Mathura"),
                 Note(2, "q2", "Krishna was born in a prison cell in Mathura city"),
                 Note(3, "q2", "Krishna was born in the prison of Mathura")]
        text = details("Krishna", book_of(3), ["q1", "q2"], notes, set())
        self.assertEqual(text.count("prison"), 1)
        self.assertIn("[1][2]", text)

    def test_every_fact_is_listed_under_its_question_with_its_sources(self):
        notes = [Note(1, "q1", FACT), Note(2, "q1", FACT), Note(3, "q2", "Krishna lifted the Govardhan hill")]
        text = details("Krishna", book_of(3), ["q1", "q2", "q3"], notes, set())
        self.assertIn("### q1", text)
        self.assertIn(f"- {FACT} [1][2] ✔ 2 independent sites", text)
        self.assertIn("Govardhan hill [3] ⚠ one source only", text)
        self.assertNotIn("### q3", text)

    def test_a_small_model_does_not_write_the_report_so_it_cannot_add_things(self):
        llm = FakeLLM()
        notes = [Note(1, "q1", FACT), Note(2, "q2", "Krishna lifted the Govardhan hill")]
        report = assemble(make_turn(llm), "Krishna", book_of(3), ["q1", "q2"], notes, 10)
        self.assertEqual(llm.seen, [])
        self.assertIn(f"## Bottom line\n{FACT} [1].", report)
        self.assertEqual(report.count(FACT), 1)  # not said again further down
        self.assertIn("Only 3 of 10 websites could be read", report)
        self.assertIn("site2.example", report)  # every website read is listed

    def test_a_bigger_model_writes_the_findings_itself(self):
        llm = FakeLLM(writes=["## Bottom line\nA deity.\n## Key findings\n- Born in Mathura [1]"], tier="medium")
        report = assemble(make_turn(llm), "Krishna", book_of(3), ["q1"], [Note(1, "q1", FACT)], 3)
        self.assertIn("A deity.", report)
        self.assertIn("## In detail", report)


if __name__ == "__main__":
    unittest.main()
