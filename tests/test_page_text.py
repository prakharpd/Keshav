import unittest

from backend.browser.page_text import excerpt_relevant, prefer_relevant_lines, query_from_url, read_relevant_page


class FakeMouse:
    def __init__(self, page):
        self.page = page

    def wheel(self, _dx, dy):
        self.page.y += dy


class FakeSearchPage:
    """Shows ads at first. After one scroll it shows the real answer."""

    url = "https://www.bing.com/search?q=temperature+new+delhi"

    def __init__(self):
        self.y = 0
        self.mouse = FakeMouse(self)

    def wait_for_timeout(self, _ms):
        return None

    def evaluate(self, _script):
        if self.y == 0:
            return "Sponsored\nAd · Buy heaters\nhttps://www.zhihu.com › question"
        return "New Delhi weather is 22°C and hazy this afternoon."

    def inner_text(self, _selector="body"):
        return self.evaluate(None)


class TestPageText(unittest.TestCase):
    def test_excerpt_must_share_question_words(self):
        self.assertTrue(excerpt_relevant("New Delhi is 22°C and hazy.", "temperature in new delhi"))
        self.assertFalse(excerpt_relevant("Gemini 3.8 Flash", "temperature in new delhi"))

    def test_scrolls_until_the_text_matches(self):
        text = read_relevant_page(FakeSearchPage(), "temperature in new delhi", scrolls=3)
        self.assertIn("22°C", text)
        self.assertIn("Delhi", text)
        self.assertNotIn("zhihu", text.lower())
        self.assertNotIn("Sponsored", text)

    def test_question_comes_from_the_address(self):
        found = query_from_url("https://www.bing.com/search?q=temperature+new+delhi")
        self.assertIn("delhi", found.lower())

    def test_keeps_lines_that_match_the_question(self):
        mixed = "Gemini 3.8 Flash launch\nNew Delhi 22°C haze\nShop air conditioners"
        kept = prefer_relevant_lines(mixed, "temperature in new delhi")
        self.assertIn("New Delhi", kept)
        self.assertNotIn("Gemini", kept)


if __name__ == "__main__":
    unittest.main()
