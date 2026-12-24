"""Bot checks and blocks: noticed, skipped, remembered, explained. Never bypassed."""

import unittest
from unittest.mock import patch

from backend.agent.lookup_pages import read_pages
from backend.agent.research import nothing_found
from backend.agent.source_book import SourceBook
from backend.web import blocked
from backend.web.hit import Hit
from backend.web.reader import Page, read_url

CLOUDFLARE = (
    "www.jaacap.org Performing security verification This website uses a security service to protect "
    "against malicious bots. This page is displayed while the website verifies you are not a bot. "
    "Verify you are human Ray ID: a6e8bfac0b15ff72 Performance and Security by Cloudflare"
)


class Fresh(unittest.TestCase):
    def setUp(self):
        blocked.blocked.clear()


class TestNoticing(Fresh):
    def test_the_cloudflare_page_of_the_bug_is_a_bot_check(self):
        self.assertTrue(blocked.bot_check_in("jaacap.org", CLOUDFLARE))

    def test_a_long_article_that_mentions_captcha_is_not(self):
        self.assertFalse(blocked.bot_check_in("How a captcha works", "A captcha is a test. " * 300))

    def test_errors_in_plain_words(self):
        self.assertIn("verify I am human", blocked.block_reason(blocked.BOT_CHECK_ERROR))
        self.assertIn("403", blocked.block_reason("HTTP 403"))
        self.assertEqual(blocked.block_reason("too little text"), "")


class TestMemory(Fresh):
    def test_a_blocked_site_is_remembered_for_a_while_then_forgotten(self):
        blocked.remember_block("a.com", "blocks automated readers")
        self.assertTrue(blocked.block_for("a.com"))
        with patch("backend.web.blocked.time.time", return_value=10**10):
            self.assertEqual(blocked.block_for("a.com"), "")

    def test_the_person_solving_the_check_clears_it(self):
        blocked.remember_block("a.com", "asked to verify I am human")
        blocked.forget_block("a.com")
        self.assertEqual(blocked.block_for("a.com"), "")


class TestReading(Fresh):
    @patch("backend.web.reader._read_with_http", return_value=Page("https://a.com/x", ok=False, error="HTTP 403", via="http"))
    @patch("backend.web.reader._read_with_browser")
    def test_a_bot_check_is_reported_and_the_site_is_not_knocked_on_again(self, browser, http):
        browser.return_value = Page("https://a.com/x", ok=False, error=blocked.BOT_CHECK_ERROR, via="browser")
        first = read_url("https://a.com/x")
        self.assertEqual(first.error, blocked.BOT_CHECK_ERROR)  # not the less useful "HTTP 403"
        second = read_url("https://a.com/other")
        self.assertEqual(second.via, "skipped")
        self.assertEqual(browser.call_count, 1)

    @patch("backend.agent.lookup_pages.read_url")
    def test_pages_of_a_blocked_site_are_skipped_and_counted(self, read):
        blocked.remember_block("a.com", "blocks automated readers (HTTP 403)")
        read.return_value = Page("https://b.com/y", "B", "text " * 200, ok=True)
        book = SourceBook()
        hits = [Hit("A", "https://a.com/x"), Hit("B", "https://b.com/y")]
        list(read_pages(hits, book, 2, set(), min_chars=50))
        self.assertEqual(len(book), 1)
        self.assertEqual(book.blocked, ["a.com"])
        self.assertEqual(read.call_count, 1)


class TestTellingTheUser(Fresh):
    def test_nothing_found_names_the_sites_and_does_not_promise_to_get_past_them(self):
        book = SourceBook()
        book.blocked = ["jaacap.org", "tandfonline.com", "jaacap.org"]
        text = nothing_found(book)
        self.assertIn("jaacap.org, tandfonline.com", text)
        self.assertIn("do not try to get past", text)

    def test_nothing_found_without_blocks_keeps_the_old_advice(self):
        self.assertIn("more specific topic", nothing_found(SourceBook()))


if __name__ == "__main__":
    unittest.main()
