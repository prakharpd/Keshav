import unittest

from backend.agent import config
from backend.browser import browser_frame_event, browser_input
from backend.browser.address import normalize_ui_url


class TestBrowserFrameEvent(unittest.TestCase):
    def test_non_browser_tool_is_silent(self):
        self.assertIsNone(browser_frame_event("web_search"))
        self.assertIsNone(browser_frame_event("ls_read"))

    def test_close_emits_closed_frame(self):
        event = browser_frame_event("close_browser")
        self.assertEqual(event["type"], "browser_frame")
        self.assertTrue(event["closed"])

    def test_headless_by_default(self):
        self.assertTrue(config.BROWSER_HEADLESS)


class TestBrowserUiUrl(unittest.TestCase):
    def test_adds_https(self):
        self.assertEqual(normalize_ui_url("amazon.in"), "https://amazon.in")

    def test_keeps_https(self):
        self.assertEqual(
            normalize_ui_url("https://www.flipkart.com/search?q=mouse"),
            "https://www.flipkart.com/search?q=mouse",
        )

    def test_plain_query_searches(self):
        self.assertEqual(
            normalize_ui_url("cheapest pizza"),
            "https://www.bing.com/search?q=cheapest+pizza",
        )

    def test_rejects_javascript(self):
        self.assertIsNone(normalize_ui_url("javascript:alert(1)"))
        self.assertIsNone(normalize_ui_url("file:///etc/passwd"))

    def test_interact_rejects_empty_action(self):
        result = browser_input({})
        self.assertFalse(result["ok"])

    def test_interact_unknown_action_without_session(self):
        result = browser_input({"action": "warp"})
        self.assertFalse(result["ok"])


if __name__ == "__main__":
    unittest.main()
