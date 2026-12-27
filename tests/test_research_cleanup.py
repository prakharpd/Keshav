"""Real report problems: book listings as facts, lost or doubled facts, a mislabelled section."""

import unittest
from unittest.mock import patch

from backend.research import academic, gather
from backend.research.book import Book
from backend.research.check import find_conflicts, repeats
from backend.research.gaps import unanswered
from backend.research.notes import Note
from backend.research.report import details
from tests.fake_llm import make_turn

CRITICISM = "What are the main criticisms?"


def book_of(count):
    book = Book()
    for number in range(count):
        book.add(f"page {number}", f"https://site{number}.example/k", "text")
    return book


class TestPapers(unittest.TestCase):
    def test_books_and_book_reviews_are_not_research_papers(self):
        abstract = {f"word{n}": [n] for n in range(60)}
        works = [{"type": kind, "title": kind, "doi": kind, "abstract_inverted_index": abstract}
                 for kind in ("book", "book-review", "article", "dataset", "review")]
        with patch.object(academic.requests, "get") as get:
            get.return_value.json.return_value = {"results": works}
            self.assertEqual([title for title, _link, _text in academic.papers("x", 5)], ["article", "review"])

    def test_a_paper_already_read_cannot_remove_another_page(self):
        book = Book()
        book.add("paper", "https://doi.example/1", "text")
        book.add("good page", "https://site.example/k", "text")
        found = [("Krishna", "https://doi.example/1", "Krishna. " * 40)]
        with patch.object(gather, "papers", lambda _subject: found), \
                patch.object(gather, "study_page", lambda *_: []):
            gather.gather_papers(make_turn(), "Krishna", ["q"], book, [], set())
        self.assertEqual([source.title for source in book.sources], ["paper", "good page"])


class TestRepeats(unittest.TestCase):
    def test_two_shared_words_do_not_make_two_facts_the_same(self):
        shown = {"kamsa killed the sons of devaki"}
        self.assertFalse(repeats("Krishna killed Kamsa", shown, {"krishna"}))
        self.assertTrue(repeats("Kamsa killed the sons of Devaki", shown, {"krishna"}))

    def test_one_disagreement_is_listed_once_however_it_is_worded(self):
        notes = [Note(1, "q", "Krishna was born around 3200 BCE"),
                 Note(1, "q", "Krishna was born near 3200 BCE by tradition"),
                 Note(2, "q", "Krishna was born in 3228 BCE"),
                 Note(2, "q", "Sri Krishna was born in Mathura in 3228 BCE")]
        self.assertEqual(len(find_conflicts(notes, book_of(2), "Krishna")), 1)


class TestCriticism(unittest.TestCase):
    def test_only_facts_that_sound_like_a_disagreement_are_listed_as_criticism(self):
        notes = [Note(1, "q1", "Krishna was born in Mathura"),
                 Note(1, "q1", "Historians note contradictions in the timeline"),
                 Note(1, CRITICISM, "The Gita holds his advice to Arjuna"),
                 Note(2, CRITICISM, "Scholars dispute the dates of his life")]
        text = details("Krishna", book_of(2), ["q1", CRITICISM], notes, set())
        criticism = text[text.index(CRITICISM):]
        self.assertIn("dispute", criticism)
        self.assertIn("contradictions", criticism)  # found by another question
        self.assertNotIn("Arjuna", criticism)
        self.assertIn("### More facts\n- The Gita holds his advice to Arjuna", text)

    def test_it_says_so_when_no_criticism_was_found(self):
        notes = [Note(1, "q1", "Born in Mathura"), Note(1, CRITICISM, "The Gita holds his advice")]
        self.assertEqual(unanswered(["q1", CRITICISM], notes), [CRITICISM])


if __name__ == "__main__":
    unittest.main()
