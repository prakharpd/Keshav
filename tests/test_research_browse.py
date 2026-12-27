"""Research reads until 10 different websites gave facts, replaces the ones that fail, and always ends."""

import unittest
from unittest.mock import patch

from backend.research import gather as browse
from backend.research.book import Book
from backend.research.notes import Note
from backend.research.relevance import is_about, subject_of
from backend.web.hit import Hit
from backend.web.reader import Page
from tests.fake_llm import make_turn

KRISHNA = "Krishna is a major deity. Krishna was born in Mathura, and Krishna grew up in Vrindavan. " * 8
OTHER = "This page sells garden chairs and tables at a low price with free delivery. " * 10


def web(kinds):
    """A pretend web. Each search finds three new sites; their kind goes in turn through `kinds`."""
    made = []

    def search(_words, limit=8):
        hits = []
        for _ in range(3):
            made.append(kinds[len(made) % len(kinds)])
            hits.append(Hit("Krishna", f"https://site{len(made)}-{made[-1]}.example/krishna", "Krishna", "test"))
        return hits, ""

    def read(url, **_kwargs):
        if "blocked" in url:
            return Page(url, ok=False, error="HTTP 403")
        return Page(url, "A page", OTHER if "other" in url else KRISHNA, True)

    return search, read


def facts_from(_turn, _topic, _questions, book, number, _asked):
    """Every page gives a fact, except the "mute" ones."""
    return [] if "mute" in book.sources[number - 1].url else [Note(number, "Who is Krishna?", "a fact")]


def browse_with(search, read, turn=None):
    book, notes = Book(), []
    with patch.object(browse, "search", search), patch.object(browse, "read_url", read), \
            patch.object(browse, "study_page", facts_from), patch.object(browse, "SHOW_BROWSER", False):
        events = list(browse.gather(turn or make_turn(), "History of Bhagwan Krishna", ["Who is Krishna?"],
                                    book, notes, set()))
    return book, [event for event in events if event["type"] == "tool_result"]


class TestBrowsing(unittest.TestCase):
    def test_it_goes_on_until_ten_websites_gave_facts(self):
        book, results = browse_with(*web(["good", "blocked", "other", "mute"]))
        self.assertEqual(len(book), 10)
        self.assertEqual(len({source.url.split("/")[2] for source in book.sources}), 10)
        self.assertTrue(book.blocked)  # blocked ones were noted and others found instead
        self.assertTrue(all("-good." in source.url for source in book.sources))  # no useless page is kept
        self.assertIn("10 of 10 websites", str(results[-1]))

    def test_it_ends_even_when_every_site_blocks(self):
        book, results = browse_with(*web(["blocked"]))
        self.assertEqual(len(book), 0)
        self.assertLessEqual(len(results), browse.MOST_SEARCHES)

    def test_one_website_counts_once_however_many_pages_it_has(self):
        def search(_words, limit=8):
            return [Hit("K", f"https://same.example/{n}", "Krishna", "test") for n in range(4)], ""

        book, _results = browse_with(search, web(["good"])[1])
        self.assertEqual(len(book), 1)

    def test_stop_stops_the_browsing(self):
        turn = make_turn()
        turn.stop.set()
        book, results = browse_with(*web(["good"]), turn=turn)
        self.assertEqual((len(book), results), (0, []))


class TestSubject(unittest.TestCase):
    def test_words_about_the_subject_are_not_the_subject(self):
        self.assertEqual(subject_of("History of Bhagwan Krishna"), "Krishna")
        self.assertEqual(subject_of("solid state batteries"), "solid state batteries")
        self.assertEqual(subject_of("history"), "history")

    def test_a_page_about_krishna_counts_for_the_history_of_bhagwan_krishna(self):
        self.assertTrue(is_about(subject_of("History of Bhagwan Krishna"), "Krishna - Wikipedia", KRISHNA))
        self.assertFalse(is_about(subject_of("History of Bhagwan Krishna"), "Garden chairs", OTHER))


if __name__ == "__main__":
    unittest.main()
