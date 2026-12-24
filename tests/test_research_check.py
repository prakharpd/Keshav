import unittest

from backend.agent.source_book import SourceBook
from backend.agent.research_bullets import add_badges, rank_bullets
from backend.agent.research_check import find_conflicts, merge_facts
from backend.agent.research_gate import is_about
from backend.agent.research_gaps import unanswered, weak_questions
from backend.agent.research_notes import NOT_A_FACT, Note
from backend.agent.research_plan import make_questions
from backend.web.hit import Hit
from backend.web.sources import kind_of, prefer_new_sites, site_key
from tests.fake_llm import ScriptedLLM, make_turn


def make_book(*urls):
    book = SourceBook()
    for url in urls:
        book.add("page", url, "text")
    return book


TOWER = "The Eiffel Tower in Paris was completed in 1889 for the World Fair"
TOWER_COPY = "Paris Eiffel Tower was completed in 1889 for the World Fair exhibition"
TOWER_WRONG = "The Eiffel Tower in Paris was completed in 1887 for the World Fair"


class TestSites(unittest.TestCase):
    def test_wikipedia_copies_are_one_site(self):
        self.assertEqual(site_key("https://en.wikipedia.org/wiki/X"), site_key("https://www.wikiwand.com/en/X"))

    def test_two_part_endings_keep_the_real_owner(self):
        self.assertEqual(site_key("https://news.bbc.co.uk/a"), "bbc.co.uk")

    def test_kinds(self):
        self.assertEqual(kind_of("https://www.nih.gov/x"), "official")
        self.assertEqual(kind_of("https://www.reddit.com/r/x"), "weak")
        self.assertEqual(kind_of("https://some-blog.example/x"), "web")

    def test_new_sites_come_first_and_weak_sites_last(self):
        hits = [Hit("a", "https://en.wikipedia.org/a"), Hit("b", "https://www.reddit.com/b"), Hit("c", "https://www.nih.gov/c")]
        order = [h.title for h in prefer_new_sites(hits, {"wikipedia"})]
        self.assertEqual(order, ["c", "a", "b"])


class TestFacts(unittest.TestCase):
    def setUp(self):
        self.book = make_book("https://a.example/1", "https://b.example/2", "https://en.wikipedia.org/3", "https://wikiwand.com/4")

    def test_same_fact_from_two_sites_is_merged_and_confirmed(self):
        notes = [Note(1, "q", TOWER), Note(2, "q", TOWER_COPY)]
        cites, _fact, sites = merge_facts(notes, self.book)[0]
        self.assertEqual((cites, sites), ([1, 2], 2))

    def test_copies_of_one_site_do_not_count_twice(self):
        notes = [Note(3, "q", TOWER), Note(4, "q", TOWER_COPY)]
        self.assertEqual(merge_facts(notes, self.book)[0][2], 1)

    def test_different_numbers_are_a_conflict(self):
        pairs = find_conflicts([Note(1, "q", TOWER), Note(2, "q", TOWER_WRONG)], self.book)
        self.assertEqual(len(pairs), 1)

    def test_same_numbers_are_not_a_conflict(self):
        self.assertEqual(find_conflicts([Note(1, "q", TOWER), Note(2, "q", TOWER_COPY)], self.book), [])

    def test_topic_words_alone_do_not_make_two_facts_the_same_thing(self):
        a = Note(1, "q", "Solid state batteries began in 1830.")
        b = Note(2, "q", "Solid state batteries charge in 30 minutes.")
        self.assertEqual(len(find_conflicts([a, b], self.book)), 1)  # without the topic they look alike
        self.assertEqual(find_conflicts([a, b], self.book, "solid state batteries"), [])

    def test_strongest_facts_come_first_and_extra_ones_are_cut(self):
        report = "## Key findings\n- one source [1]\n- two sites [1][2]\n- another one [2]"
        lines = rank_bullets(report, self.book, 2).splitlines()
        self.assertEqual(lines, ["## Key findings", "- two sites [1][2]", "- one source [1]"])

    def test_badges_are_added_by_code(self):
        report = "- Built in 1889 [1][2]\n- Costs a lot [1]\nplain line [1]"
        lines = add_badges(report, self.book).splitlines()
        self.assertTrue(lines[0].endswith("✔ 2 independent sites"))
        self.assertTrue(lines[1].endswith("⚠ one source only"))
        self.assertEqual(lines[2], "plain line [1]")


class TestPageAndNotes(unittest.TestCase):
    def test_page_must_talk_about_the_topic(self):
        self.assertTrue(is_about("solid state batteries", "Battery news", "A solid state battery replaces the liquid. Each solid state battery is safer."))
        self.assertFalse(is_about("krishna", "ChatGPT", "How to use ChatGPT in Vietnamese"))

    def test_page_that_only_shares_some_words_is_not_about_the_topic(self):
        garbage = "Garbage is waste. Solid waste of the state. Old batteries are thrown away. " + "x " * 3000
        self.assertFalse(is_about("solid state batteries", "Garbage - Wikipedia", garbage))

    def test_notes_about_the_page_are_not_facts(self):
        self.assertTrue(NOT_A_FACT.search("The text mentions the date November 13, but it is not relevant"))
        self.assertFalse(NOT_A_FACT.search("Krishna is the eighth avatar of Vishnu"))


class TestPlan(unittest.TestCase):
    def test_last_question_always_asks_for_criticism(self):
        llm = ScriptedLLM([{"questions": ["What is Krishna?", "Where does Krishna come from?"]}])
        questions = make_questions(make_turn(llm, "krishna"), "Krishna")
        self.assertIn("criticisms", questions[-1])

    def test_plan_still_works_when_the_model_fails(self):
        questions = make_questions(make_turn(ScriptedLLM(["nonsense"]), "krishna"), "Krishna")
        self.assertGreaterEqual(len(questions), 2)

    def test_weak_and_unanswered_questions(self):
        book = make_book("https://a.example/1", "https://b.example/2")
        notes = [Note(1, "q1", "fact one here"), Note(2, "q1", "fact two here"), Note(1, "q2", "fact three here")]
        self.assertEqual(weak_questions(["q1", "q2", "q3"], notes, book), ["q2", "q3"])
        self.assertEqual(unanswered(["q1", "q2", "q3"], notes), ["q3"])


if __name__ == "__main__":
    unittest.main()
