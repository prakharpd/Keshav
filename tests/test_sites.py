"""Sites: which ones count as the same, and which are trusted more."""

import unittest

from backend.web.hit import Hit
from backend.web.sources import kind_of, prefer_new_sites, site_key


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


if __name__ == "__main__":
    unittest.main()
