import unittest

from backend.agent.shop_reply import build_shop_reply
from backend.browser.shop_page import extract_shop_products, format_shop_listings, parse_shop_listings
from backend.browser.shop_parse import normalize_product


class FakeShopPage:
    url = "https://www.amazon.in/s?k=gaming+laptop&s=price-asc-rank"

    def evaluate(self, _script):
        return [
            {
                "title": "Acer Nitro 5 Gaming Laptop",
                "price": "₹54,990",
                "url": "https://www.amazon.in/dp/B0ABC123",
            },
            {
                "title": "Nav",
                "price": "",
                "url": "https://www.amazon.in/gp/help",
            },
            {
                "title": "Lenovo LOQ 15 Gaming Laptop",
                "price": "Rs. 62,990",
                "url": "https://www.amazon.in/dp/B0DEF456?ref=sr_1",
            },
        ]

    def wait_for_selector(self, *_args, **_kwargs):
        return None


class TestShopExtract(unittest.TestCase):
    def test_extract_skips_empty_and_normalizes(self):
        products = extract_shop_products(FakeShopPage())
        self.assertEqual(len(products), 2)
        self.assertEqual(products[0]["title"], "Acer Nitro 5 Gaming Laptop")
        self.assertEqual(products[0]["price"], "₹54,990")
        self.assertEqual(products[1]["price"], "₹62,990")
        self.assertNotIn("?", products[1]["url"])

    def test_flipkart_p_listing_is_kept(self):
        item = normalize_product(
            {
                "title": "Prittec Intel Celeron N4020 Laptop 8GB RAM 256GB SSD",
                "price": "₹14,999",
                "url": "https://www.flipkart.com/prittec-intel-celeron/p/itmabcdef",
            }
        )
        self.assertIsNotNone(item)
        self.assertEqual(item["price"], "₹14,999")
        self.assertIn("/p/", item["url"])

    def test_format_parse_roundtrip(self):
        products = [
            normalize_product(
                {
                    "title": "Acer Nitro 5 Gaming Laptop",
                    "price": "₹54,990",
                    "url": "https://www.amazon.in/dp/B0ABC123",
                }
            )
        ]
        text = format_shop_listings(products)
        self.assertIn("PRODUCTS (1):", text)
        parsed = parse_shop_listings(text)
        self.assertEqual(parsed[0]["title"], "Acer Nitro 5 Gaming Laptop")
        self.assertEqual(parsed[0]["price"], "₹54,990")
        self.assertEqual(parsed[0]["url"], "https://www.amazon.in/dp/B0ABC123")

    def test_no_listings_does_not_invent(self):
        text = build_shop_reply("gaming laptop", [])
        self.assertNotIn("Lenovo", text)
        self.assertIn("could not read live prices", text.lower())


if __name__ == "__main__":
    unittest.main()
