import unittest

from backend.agent.shop_reply import build_shop_reply
from backend.browser.shop_page import format_shop_listings


class TestShopListingClean(unittest.TestCase):
    def test_strips_ref_and_skips_junk_and_duplicates(self):
        rows = [
            {
                "title": 'Neopticon EBook 11.6" HD Laptop | Celeron N4020',
                "price": "₹13,702",
                "url": "https://www.amazon.in/Neopticon/dp/B0G2MT8YVV/ref=sr_1_1",
            },
            {
                "title": "10.1 Inch Mini Laptop, Android 12 Netbook, Quad Core",
                "price": "₹16,562",
                "url": "https://www.amazon.in/HBESTORE/dp/B0CL779C4X/ref=sr_1_5",
            },
            {
                "title": "𝗛𝗣𝗣𝗿𝗼𝗯𝗼𝗼𝗸Model 640 G2 Business Laptop | Win10 (Refab)",
                "price": "₹18,900",
                "url": "https://www.amazon.in/HP/dp/B0HLG226VL/ref=sr_1_6",
            },
            {
                "title": "Acer Aspire 3 Laptop | Ryzen 5 | 8GB RAM | 512GB SSD",
                "price": "₹32,990",
                "url": "https://www.amazon.in/Acer-Aspire/dp/B0REAL1234/ref=sr_1_12",
            },
            {
                "title": "Acer Aspire 3 Laptop | Ryzen 5 | 8GB RAM | 512GB SSD",
                "price": "₹33,490",
                "url": "https://www.amazon.in/Acer-Aspire/dp/B0COPY9999/ref=sr_1_13",
            },
        ]
        text = format_shop_listings(rows)
        self.assertIn("Acer Aspire 3", text)
        self.assertIn("₹32,990", text)
        self.assertIn("/dp/B0REAL1234", text)
        self.assertNotIn("/ref=", text)
        self.assertNotIn("EBook", text)
        self.assertNotIn("Android 12", text)
        self.assertNotIn("Refab", text)
        self.assertNotIn("B0COPY9999", text)
        self.assertIn("PRODUCTS (1):", text)

    def test_skips_unicode_spam_url(self):
        rows = [
            {
                "title": "HPProbookModel 640 | G3 Business Laptop | INTELi5 7th Gen",
                "price": "₹19,500",
                "url": (
                    "https://www.amazon.in/%F0%9D%97%9B%F0%9D%97%A3Model-640-G3/"
                    "dp/B0HTK2Y77Q"
                ),
            },
            {
                "title": "Lenovo IdeaPad Slim 3 Laptop | 8GB RAM | 512GB SSD",
                "price": "₹34,990",
                "url": "https://www.amazon.in/Lenovo-IdeaPad/dp/B0GOOD1111",
            },
        ]
        text = format_shop_listings(rows)
        self.assertNotIn("HPProbook", text)
        self.assertNotIn("B0HTK2Y77Q", text)
        self.assertIn("IdeaPad Slim 3", text)


if __name__ == "__main__":
    unittest.main()
