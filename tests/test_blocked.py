"""Bot checks and blocks: noticed, skipped, remembered for a while, never bypassed."""

import unittest
from unittest.mock import MagicMock, patch

from backend.web import blocked
from backend.web.reader import Page, read_url

CHECK_PAGE = ("www.journal.example Performing security verification. This website uses a security service to protect "
              "against malicious bots. Verify you are human")
ARTICLE = "<p>" + "Tom &amp; Jerry chase each other through the house. " * 9 + "</p>"


def reply(body, status=200):
    page = f"<html><head><title>Tom &amp; Jerry&#8217;s page</title></head><body><article>{body}</article></body></html>"
    return MagicMock(ok=status < 400, status_code=status, text=page, encoding="utf-8", url="https://a.example/x",
                     headers={"content-type": "text/html"})


class Fresh(unittest.TestCase):
    def setUp(self):
        blocked.blocked.clear()
        self.addCleanup(blocked.blocked.clear)


class TestNoticing(Fresh):
    def test_a_check_page_is_noticed(self):
        self.assertTrue(blocked.bot_check_in("journal.example", CHECK_PAGE))
        self.assertTrue(blocked.bot_check_in("Just a moment...", ""))

    def test_an_article_about_captchas_is_not_a_check(self):
        self.assertFalse(blocked.bot_check_in("How a captcha works", "A captcha is a test. " * 300))

    def test_the_reason_in_plain_words(self):
        self.assertIn("verify I am human", blocked.block_reason(blocked.BOT_CHECK_ERROR))
        self.assertIn("403", blocked.block_reason("HTTP 403"))
        self.assertEqual(blocked.block_reason("The page had no readable text."), "")


class TestRemembering(Fresh):
    def test_a_site_is_left_alone_for_a_while(self):
        blocked.remember_block("a.example", "blocks automated readers")
        self.assertTrue(blocked.block_for("a.example"))
        with patch("backend.web.blocked.time.time", return_value=10**10):
            self.assertEqual(blocked.block_for("a.example"), "")

    def test_after_you_ticked_the_box_it_is_tried_again(self):
        blocked.remember_block("a.example", "asked to verify I am human")
        blocked.forget_block("a.example")
        self.assertEqual(blocked.block_for("a.example"), "")

    @patch("backend.web.reader._read_with_http", return_value=Page("https://a.example/x", ok=False, error="HTTP 403"))
    @patch("backend.web.reader._read_with_browser")
    def test_the_same_site_is_not_knocked_on_twice(self, browser, _http):
        browser.return_value = Page("https://a.example/x", ok=False, error=blocked.BOT_CHECK_ERROR)
        self.assertEqual(read_url("https://a.example/x").error, blocked.BOT_CHECK_ERROR)
        self.assertEqual(read_url("https://a.example/other").via, "skipped")
        self.assertEqual(browser.call_count, 1)


class TestReading(Fresh):
    def test_codes_in_a_title_become_letters(self):
        with patch("backend.web.reader.requests.get", return_value=reply(ARTICLE)):
            page = read_url("https://a.example/x", use_browser=False)
        self.assertEqual((page.ok, page.title), (True, "Tom & Jerry’s page"))

    def test_a_refused_page_is_not_shown_as_an_answer(self):
        with patch("backend.web.reader.requests.get", return_value=reply(ARTICLE, status=403)):
            page = read_url("https://a.example/x", use_browser=False)
        self.assertEqual((page.ok, page.text), (False, ""))


if __name__ == "__main__":
    unittest.main()
