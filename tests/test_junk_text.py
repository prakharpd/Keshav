import unittest

from backend.browser.junk_text import clean_visible_text


class TestCleanVisibleText(unittest.TestCase):
    def test_drops_menu_lines_keeps_headline(self):
        raw = "\n".join(
            ["Skip to content", "Register", "Sign In", "Home", "News",
             "Dozens injured as Israel anti-government protests turn violent", "1 hr ago", "UK"]
        )
        cleaned = clean_visible_text(raw)
        self.assertIn("Dozens injured", cleaned)
        self.assertNotIn("Skip to content", cleaned)
        self.assertNotIn("Register", cleaned)

    def test_drops_bing_chrome(self):
        raw = "\n".join(
            ["Earn points with every search when you sign in.",
             "Don’t have an account?Sign up",
             "Sanae Takaichi is the current prime minister of Japan, serving since October 21, 2025."]
        )
        cleaned = clean_visible_text(raw)
        self.assertIn("Sanae Takaichi", cleaned)
        self.assertNotIn("Earn points", cleaned)

    def test_drops_search_page_ads_and_chrome(self):
        raw = "\n".join(
            ["Add it now", "Accessibility Feedback", "tell me about tokyo", "5,090,000 results",
             "AI Overview", "viator.com", "Top 10 Things To Do In Tokyo - Best Tokyo Tours & Activities",
             "Sponsored",
             "Tokyo is Japan's capital and largest city, known for its mix of tradition and modern life."]
        )
        cleaned = clean_visible_text(raw)
        self.assertIn("Japan's capital", cleaned)
        for junk in ("Accessibility Feedback", "5,090,000", "viator.com", "Sponsored"):
            self.assertNotIn(junk, cleaned)

    def test_drops_zhihu_and_chinese_results(self):
        raw = "\n".join(
            ["https://www.zhihu.com › question",
             "如何看待谷歌使用 AI 发布 17.8 亿行 Lean 代码的证明，宣称解决余氏 …",
             "Gemini是谷歌推出的多模态AI基座模型，深度整合谷歌生态",
             "New Delhi weather is 22°C and hazy this afternoon."]
        )
        cleaned = clean_visible_text(raw)
        self.assertIn("New Delhi weather", cleaned)
        self.assertNotIn("zhihu", cleaned.lower())
        self.assertNotIn("谷歌", cleaned)

    def test_drops_sponsored_copy(self):
        raw = "\n".join(
            ["Sponsored · Shop air conditioners in Delhi", "Ad · Buy a weather station",
             "New Delhi is 22°C and hazy this afternoon according to IMD."]
        )
        cleaned = clean_visible_text(raw)
        self.assertIn("22°C", cleaned)
        self.assertNotIn("Sponsored", cleaned)
        self.assertNotIn("Ad ·", cleaned)


if __name__ == "__main__":
    unittest.main()
