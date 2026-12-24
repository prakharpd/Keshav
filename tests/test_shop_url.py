import unittest

from backend.agent.browse_targets import shop_search_url
from backend.agent.shop_words import product_query, wants_price_sort


class TestShopUrl(unittest.TestCase):
    def test_cheapest_amazon_sorts_by_price(self):
        text = "find me cheapest gaming laptop from amazon"
        self.assertEqual(product_query(text).lower(), "gaming laptop")
        self.assertTrue(wants_price_sort(text))
        url = shop_search_url(text)
        self.assertIn("amazon.in/s", url)
        self.assertIn("gaming", url.lower())
        self.assertIn("price-asc-rank", url)

    def test_best_amazon_is_not_price_sorted(self):
        url = shop_search_url("best gaming laptop from amazon")
        self.assertIn("amazon.in/s", url)
        self.assertNotIn("price-asc-rank", url)

    def test_cheapest_flipkart_sorts_by_price(self):
        url = shop_search_url("cheapest wireless mouse on flipkart")
        self.assertIn("flipkart.com/search", url)
        self.assertIn("sort=price_asc", url)
        self.assertNotIn("what", url.lower())

    def test_what_is_the_cheapest_laptop_in_flipkart(self):
        text = "what is the cheapest laptop in flipkart ?"
        self.assertEqual(product_query(text).lower(), "laptop")
        url = shop_search_url(text)
        self.assertIn("q=laptop", url)
        self.assertIn("sort=price_asc", url)
        self.assertNotIn("what", url.lower())

    def test_zomato_and_myntra_get_canonical_urls(self):
        zomato = shop_search_url("cheapest pizza on zomato")
        self.assertIn("zomato.com/search", zomato)
        self.assertIn("pizza", zomato.lower())
        myntra = shop_search_url("running shoes on myntra")
        self.assertIn("myntra.com", myntra)


if __name__ == "__main__":
    unittest.main()
