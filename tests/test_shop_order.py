"""Cheapest and most expensive are a sort order, not words to search for."""

import unittest
from unittest.mock import patch

from backend.tools import shop
from backend.web.shop_pick import matches, pick_rows
from backend.web.shop_urls import shop_url
from backend.web.shop_words import price_order
from tests.fake_llm import make_turn

PRICES = {"Apple Macbook Air M5 13 inch": "₹1,37,990", "Apple Macbook Neo A18 Pro": "₹75,990",
          "Apple Macbook Pro M5 Max 16 inch": "₹3,89,900", "Apple Macbook Air M5 15 inch": "₹1,87,990"}
ROWS = [{"title": title, "price": price, "url": f"https://www.flipkart.com/{n}/p/{n}"}
        for n, (title, price) in enumerate(PRICES.items())]


class TestWords(unittest.TestCase):
    def test_which_order_is_asked_for(self):
        for text in ("most expensive macbook", "costliest phone", "laptops price high to low"):
            self.assertEqual(price_order(text), "high", text)
        for text in ("cheapest i phone", "least expensive laptop", "most affordable tv"):
            self.assertEqual(price_order(text), "low", text)
        for text in ("price of iphone 16", "highest rated laptop"):
            self.assertEqual(price_order(text), "", text)

    def test_the_product_is_left_without_the_order_words(self):
        for text, product in (("most expensive macbook on flipkart", "macbook"),
                              ("tell me cheapest I phone from flipkart", "iphone"),
                              ("Cheapest Mac Book", "macbook"), ("costliest one plus on amazon", "oneplus")):
            self.assertEqual(shop.product_in(text).lower(), product, text)

    def test_the_shop_is_asked_to_sort_both_ways(self):
        self.assertIn("price_desc", shop_url("flipkart", "macbook", "high"))
        self.assertIn("price-desc-rank", shop_url("amazon", "macbook", "high"))
        self.assertNotIn("sort", shop_url("flipkart", "macbook"))


def row(title, price):
    return {"title": title, "price": price, "url": "https://x.in/p/1"}


class TestPicking(unittest.TestCase):
    def test_a_case_for_a_phone_is_not_the_cheapest_phone(self):
        phones = [row("Apple iPhone 16e 128 GB", "₹69,900"), row("Apple iPhone 16 128 GB", "₹71,999")]
        cases = [row("Nillkin for iPhone 15 Plus Case with Camera Cover", "₹499"),
                 row("Spigen iPhone 16 Case", "₹999")]
        rows, exact = pick_rows("iphone", phones + cases, "low", 5)
        self.assertEqual([r["price"] for r in rows], ["₹69,900", "₹71,999"])
        self.assertEqual(pick_rows("iphone case", phones + cases, "low", 1)[0][0]["price"], "₹499")

    def test_a_phone_listing_need_not_say_phone(self):
        rows, exact = pick_rows("samsung phone", [row("Samsung Galaxy F07 (Green, 64 GB)", "₹12,789")], "low", 5)
        self.assertEqual((len(rows), exact), (1, True))

    def test_without_a_model_number_every_kind_counts(self):
        self.assertTrue(matches("macbook", "Apple Macbook Air M5"))
        self.assertTrue(matches("iphone", "Apple Iphone 15 Plus"))
        self.assertTrue(matches("macbook m5", "Apple Macbook Air M5"))
        self.assertFalse(matches("iphone 16", "Apple Iphone 16 Plus"))

    def test_the_app_sorts_by_price_itself(self):
        high = [row["price"] for row in pick_rows("macbook", ROWS, "high", 3)[0]]
        self.assertEqual(high, ["₹3,89,900", "₹1,87,990", "₹1,37,990"])
        self.assertEqual(pick_rows("macbook", ROWS, "low", 1)[0][0]["price"], "₹75,990")
        self.assertEqual(pick_rows("macbook", ROWS, "", 1)[0][0]["price"], "₹1,37,990")

    def test_the_most_expensive_macbook_from_start_to_end(self):
        text = "\n".join(f"{n}. {r['title']} | {r['price']} | {r['url']}" for n, r in enumerate(ROWS, 1))
        opened = []
        with patch.object(shop, "browser_open", lambda url: opened.append(url) or "Opened"), \
                patch.object(shop, "browser_run", lambda _work: ("Flipkart", text)):
            turn = make_turn(message="most expensive macbook on flipkart")
            result = shop.shop_price({"input": "most expensive macbook"}, turn)
        self.assertEqual(opened, ["https://www.flipkart.com/search?q=macbook&sort=price_desc"])
        self.assertNotIn("No listing matched", result.reply)
        self.assertIn("most expensive first", result.reply)
        self.assertLess(result.reply.index("3,89,900"), result.reply.index("75,990"))

    def test_a_shop_that_shows_nothing_when_sorting_is_read_without_it(self):
        text = "\n".join(f"{n}. {r['title']} | {r['price']} | {r['url']}" for n, r in enumerate(ROWS, 1))
        opened = []
        with patch.object(shop, "browser_open", lambda url: opened.append(url) or "Opened"), \
                patch.object(shop, "browser_run", lambda _work: ("Amazon", "" if "rank" in opened[-1] else text)):
            turn = make_turn(message="most expensive macbook on amazon")
            result = shop.shop_price({"input": "macbook"}, turn)
        self.assertEqual(len(opened), 2)
        self.assertIn("3,89,900", result.reply)
        self.assertIn("would not sort by price here", result.reply)

    def test_other_products_are_never_listed_as_the_answer(self):
        text = "1. HP Victus Gaming Laptop 15 | ₹1,24,990 | https://www.amazon.in/a/dp/B000000001"
        with patch.object(shop, "browser_open", lambda _url: "Opened"), \
                patch.object(shop, "browser_run", lambda _work: ("Amazon", text)):
            result = shop.shop_price({"input": "macbook"}, make_turn(message="macbook on amazon"))
        self.assertFalse(result.ok)
        self.assertEqual(result.try_elsewhere, "Amazon")
        self.assertIn("none of them is “macbook”", result.reply)
        self.assertNotIn("HP Victus", result.reply)


if __name__ == "__main__":
    unittest.main()
