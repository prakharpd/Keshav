import unittest

from backend.agent.source_book import SourceBook
from backend.agent.grounded import clean_citations, finish, looks_insufficient


class TestGrounded(unittest.TestCase):
    def test_clean_citations_drops_invented_numbers(self):
        self.assertEqual(clean_citations("Yes [1] and no [7]", 2), "Yes [1] and no")

    def test_finish_builds_sources_from_real_pages(self):
        book = SourceBook()
        book.add("Canberra - Wikipedia", "https://en.wikipedia.org/wiki/Canberra", "text")
        out = finish("Canberra is the capital [1].", book)
        self.assertIn("**Sources**", out)
        self.assertIn("(https://en.wikipedia.org/wiki/Canberra)", out)

    def test_source_list_copied_by_the_model_is_removed(self):
        book = SourceBook()
        book.add("Canberra - Wikipedia", "https://en.wikipedia.org/wiki/Canberra", "text")
        out = finish("Canberra is the capital [1].\n\n[1] Canberra - Wikipedia (en.wikipedia.org)", book)
        self.assertEqual(out.count("Canberra - Wikipedia"), 1)

    def test_insufficient_phrases(self):
        self.assertTrue(looks_insufficient("The sources do not contain the price."))
        self.assertFalse(looks_insufficient("Canberra is the capital of Australia."))

    def test_number_question_needs_a_number(self):
        self.assertTrue(looks_insufficient("The captain is Pat Cummins [2].", "how old is the captain"))
        self.assertFalse(looks_insufficient("He is 33 years old [2].", "how old is the captain"))

    def test_source_mark_is_not_a_number(self):
        self.assertTrue(looks_insufficient("He is the captain [1].", "how old is he"))


if __name__ == "__main__":
    unittest.main()
