"""A site that refuses the browser is told in plain words and remembered. It is never bypassed."""

import unittest
from unittest.mock import patch

from backend.tools import open_page as open_page_tool
from backend.tools.refused import failed, refusal
from backend.tools.registry import TOOLS
from backend.web import blocked
from backend.web.reader import Page, read_url
from tests.fake_llm import make_turn

PLAYWRIGHT_ERROR = ("Page.goto: net::ERR_HTTP2_PROTOCOL_ERROR at https://www.zomato.com/search?q=food\n"
                    "Call log:\n  - navigating to \"https://www.zomato.com/search?q=food\", waiting until \"domcontentloaded\"")
SHOP = next(tool for tool in TOOLS if tool.name == "shop_price")


class Fresh(unittest.TestCase):
    def setUp(self):
        blocked.blocked.clear()
        self.addCleanup(blocked.blocked.clear)


class TestRecognising(Fresh):
    def test_a_site_cutting_the_connection_is_a_refusal(self):
        for error in (PLAYWRIGHT_ERROR, "Page.goto: net::ERR_HTTP_RESPONSE_CODE_FAILURE at https://a.example/",
                      'Navigation to "https://a.example/" is interrupted by another navigation to "chrome-error://chromewebdata/"'):
            self.assertIn("automated browsers", blocked.block_reason(error))

    def test_a_dead_network_is_not(self):
        for error in ("Page.goto: net::ERR_NAME_NOT_RESOLVED at https://a.example/", "net::ERR_INTERNET_DISCONNECTED",
                      "Page.goto: Timeout 20000ms exceeded."):
            self.assertEqual(blocked.block_reason(error), "")

    def test_the_site_is_said_in_plain_words_and_remembered(self):
        result = refusal("https://www.zomato.com/search?q=food", "net::ERR_HTTP2_PROTOCOL_ERROR")
        self.assertEqual(result.reply, "zomato.com refuses automated browsers, so I can't read it.")
        self.assertEqual((result.ok, result.try_elsewhere), (False, "zomato.com"))
        self.assertIn("automated browsers", blocked.block_for("zomato.com"))

    def test_other_errors_are_not_a_refusal(self):
        self.assertIsNone(refusal("https://a.example", "The page had no readable text."))

    def test_playwrights_call_log_is_never_shown(self):
        self.assertNotIn("Call log", failed(SHOP, Exception(PLAYWRIGHT_ERROR)).reply)
        other = failed(SHOP, Exception("disk is full\nmore lines\nand more"))
        self.assertEqual(other.reply, "I could not do that: disk is full")


class TestReading(Fresh):
    @patch("backend.web.reader._read_with_http", return_value=Page("https://a.example/", ok=False, error="ConnectionError"))
    @patch("backend.web.reader._read_with_browser", return_value=Page("https://a.example/", ok=False, error=PLAYWRIGHT_ERROR))
    def test_the_browsers_refusal_is_not_lost_when_plain_http_fails_another_way(self, _browser, _http):
        self.assertIn("ERR_HTTP2", read_url("https://a.example/").error)
        self.assertIn("automated browsers", blocked.block_for("a.example"))

    def test_open_page_says_it_and_flags_the_site(self):
        with patch.object(open_page_tool, "read_url", return_value=Page("https://www.zomato.com/", ok=False, error=PLAYWRIGHT_ERROR)):
            result = open_page_tool.open_page({"input": "https://www.zomato.com/"}, make_turn(message="open https://www.zomato.com/"))
        self.assertEqual(result.try_elsewhere, "zomato.com")
        self.assertIn("refuses automated browsers", result.reply)


