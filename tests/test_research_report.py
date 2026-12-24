"""The report says honestly what it was built from."""

import unittest

from backend.agent.research_report import assemble
from backend.agent.source_book import SourceBook


class TestReportHonesty(unittest.TestCase):
    def make_report(self):
        book = SourceBook()
        book.add("Full page", "https://a.com/x", "word " * 400)
        book.add("Only a summary", "https://b.com/y", "A short search summary.")
        text = "## Bottom line\nThings happen.\n\n## Key findings\n- A fact [1].\n- Another fact [2]."
        return assemble("Topic", text, book, ["q1", "q2"], [([1], "A fact", 1)], [], [])

    def test_the_method_line_counts_pages_and_summaries_apart(self):
        self.assertIn("1 pages read and 1 search summaries", self.make_report())

    def test_a_source_that_was_only_a_summary_is_labelled(self):
        report = self.make_report()
        self.assertIn("(general web, search summary only)", report)
        self.assertIn("[Full page](https://a.com/x) (general web)", report)


if __name__ == "__main__":
    unittest.main()
