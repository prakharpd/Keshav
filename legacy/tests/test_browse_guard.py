import unittest

from backend.agent.agent_core import _maybe_force_tool
from backend.agent.browse_targets import product_query, shop_search_url


class TestForceSearchBeforeInventing(unittest.TestCase):
    def test_live_fact_with_no_tools_forces_web_search(self):
        forced = _maybe_force_tool(
            [],
            {"kind": "final", "text": "Here is some news I made up."},
            needs_browse=True,
            user_message="what is the latest news?",
        )
        self.assertEqual(forced[0], "web_search")
        self.assertIn("news", forced[1]["query"].lower())

    def test_chosen_tool_is_not_overridden(self):
        forced = _maybe_force_tool(
            [],
            {"kind": "tool", "name": "fetch_url", "args": {"url": "https://www.bbc.com/news"}},
            needs_browse=True,
            user_message="latest news",
        )
        self.assertIsNone(forced)


class TestForceReadAfterOpen(unittest.TestCase):
    def test_early_final_answer_after_open_forces_read(self):
        forced = _maybe_force_tool(
            ["open_page"],
            {"kind": "final", "text": "Here is some news I made up."},
        )
        self.assertEqual(forced, ("read_page", {}))

    def test_read_allows_stop(self):
        forced = _maybe_force_tool(
            ["open_page", "read_page"],
            {"kind": "final", "text": "Storm hits coast"},
        )
        self.assertIsNone(forced)

    def test_web_search_allows_stop(self):
        forced = _maybe_force_tool(
            ["web_search"],
            {"kind": "final", "text": "Headlines from search"},
            last_result="Search results:\n- A story",
        )
        self.assertIsNone(forced)

    def test_empty_web_search_opens_bing(self):
        forced = _maybe_force_tool(
            ["web_search"],
            {"kind": "final", "text": "I could not find any parseable results"},
            needs_browse=True,
            user_message="latest news",
            last_result="Search returned no parseable results.",
        )
        self.assertEqual(forced[0], "open_page")
        self.assertIn("bing.com/search", forced[1]["url"])

    def test_amazon_query_opens_amazon_first(self):
        forced = _maybe_force_tool(
            [],
            {"kind": "final", "text": "The cheapest laptop is $199"},
            needs_browse=True,
            user_message="find me cheapest gaming laptop from amazon",
        )
        self.assertEqual(forced[0], "open_page")
        self.assertIn("amazon.in", forced[1]["url"])
        self.assertIn("gaming", forced[1]["url"].lower())
        self.assertIn("price-asc-rank", forced[1]["url"])

    def test_amazon_open_forces_read_not_guess(self):
        forced = _maybe_force_tool(
            ["open_page"],
            {"kind": "final", "text": "Lenovo Yoga is cheapest"},
            needs_browse=True,
            user_message="find me cheapest gaming laptop from amazon",
        )
        self.assertEqual(forced, ("read_page", {}))

    def test_close_without_read_forces_read(self):
        forced = _maybe_force_tool(
            ["open_page"],
            {"kind": "tool", "name": "close_browser", "args": {}},
        )
        self.assertEqual(forced, ("read_page", {}))


class TestShopUrl(unittest.TestCase):
    def test_amazon_product_query(self):
        self.assertEqual(
            product_query("find me cheapest gaming laptop from amazon").lower(),
            "gaming laptop",
        )
        url = shop_search_url("find me cheapest gaming laptop from amazon")
        self.assertIn("amazon.in/s", url)
        self.assertIn("gaming", url.lower())
        self.assertIn("price-asc-rank", url)


if __name__ == "__main__":
    unittest.main()
