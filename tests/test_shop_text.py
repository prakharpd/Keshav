import unittest

from backend.agent.shop_reply import build_shop_reply
from backend.browser.shop_page import format_shop_listings


class TestShopReplyText(unittest.TestCase):
    def test_user_reply_uses_short_markdown_links(self):
        text = build_shop_reply(
            "laptop",
            [
                {
                    "title": (
                        'Neopticon BrowseBook 15.6" FHD IPS Laptop | '
                        "Best Student & Office Work Laptop | Celeron N4020 | "
                        "8GB RAM | 256GB SSD | Windows 11"
                    ),
                    "price": "₹14,999",
                    "url": "https://www.amazon.in/Neopticon-BrowseBook/dp/B0FC656XGK",
                }
            ],
            store="Amazon",
        )
        self.assertIn("Lowest prices for **laptop** on Amazon", text)
        self.assertIn("**1. Neopticon BrowseBook 15.6\" FHD IPS Laptop**", text)
        self.assertIn("Celeron N4020", text)
        self.assertIn("**₹14,999**", text)
        self.assertIn(
            "[View on Amazon](https://www.amazon.in/Neopticon-BrowseBook/dp/B0FC656XGK)",
            text,
        )
        self.assertNotIn("PRODUCTS (", text)
        self.assertNotIn("Best Student", text)

    def test_link_label_follows_the_site(self):
        flipkart = build_shop_reply(
            "mouse",
            [
                {
                    "title": "Logitech M90 Mouse",
                    "price": "₹399",
                    "url": "https://www.flipkart.com/logitech-m90/p/itm123",
                }
            ],
        )
        self.assertIn("[View on Flipkart](https://www.flipkart.com/logitech-m90/p/itm123)", flipkart)
        self.assertIn("on Flipkart", flipkart)
        self.assertNotIn("View on Amazon", flipkart)

        zomato = build_shop_reply(
            "pizza",
            [
                {
                    "title": "Domino's Pizza | Koramangala",
                    "price": "₹299",
                    "url": "https://www.zomato.com/bangalore/dominos-pizza-koramangala",
                }
            ],
        )
        self.assertIn("[View on Zomato](https://www.zomato.com/bangalore/dominos-pizza-koramangala)", zomato)
        self.assertNotIn("View on Amazon", zomato)


if __name__ == "__main__":
    unittest.main()
