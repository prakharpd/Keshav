"""Using a website: what to click, what to search for, and what code decides alone."""

import unittest
from unittest.mock import MagicMock, patch

from backend.agent.gate import offered
from backend.agent.obvious import obvious_choice
from backend.agent.on_page import click_words
from backend.browser.elements import controls
from backend.tools.site_search import result_links, site_in, words_in
from tests.fake_llm import FakeLLM, make_turn

PAGE = "https://en.wikipedia.org/wiki/Alan_Turing"


def first_choice(message, page=PAGE):
    """(tool name, input) that code picks, with this page open in the live view."""
    with patch("backend.tools.when.page_address", return_value=page):
        turn = make_turn(FakeLLM(), message)
        picked = obvious_choice(turn, offered(turn))
    return (picked[0].name, picked[1].get("input", "")) if picked else None


class TestElements(unittest.TestCase):
    def test_refs_after_moving_to_another_page_are_found(self):
        page = MagicMock()
        page.aria_snapshot.return_value = ('- link "Home" [ref=e3]\n  - link "Enigma machine" [ref=f1e356] [cursor=pointer]:\n'
                                           '- searchbox "Search" [ref=f2e9]')
        self.assertEqual([c["ref"] for c in controls(page)], ["e3", "f1e356", "f2e9"])


class TestWords(unittest.TestCase):
    def test_the_site_and_the_words(self):
        for message in ("go to en.wikipedia.org and search for alan turing",
                        "open wikipedia, search alan turing and tell me when he was born"):
            self.assertEqual(site_in(message), "https://en.wikipedia.org")
            self.assertEqual(words_in(message), "alan turing")
        self.assertEqual(words_in("search for lofi music on youtube"), "lofi music")

    def test_a_product_name_is_not_a_site(self):
        self.assertEqual(site_in("search for the latest news on github copilot"), "")

    def test_what_to_click(self):
        self.assertEqual(click_words("please click on the Sign in button and tell me what it says"), "Sign in")
        self.assertEqual(click_words("what happens when I click it?"), "")

    def test_links_about_the_words_come_first(self):
        links = [("About this website", "https://a.example/1"), ("Lofi music for study", "https://a.example/2")]
        self.assertEqual(result_links(links, "lofi music"), [("Lofi music for study", "https://a.example/2")])


class TestChoices(unittest.TestCase):
    def test_page_orders_need_no_model(self):
        self.assertEqual(first_choice("click on the link Enigma machine"), ("click_on", "Enigma machine"))
        self.assertEqual(first_choice("go back"), ("go_back", ""))
        self.assertEqual(first_choice("what does this page say about poland?"), ("read_page", ""))
        self.assertEqual(first_choice("search youtube for lofi music"), ("search_site", ""))

    def test_without_an_open_page_there_is_nothing_to_click(self):
        self.assertIsNone(first_choice("click on the link Enigma machine", page=""))


if __name__ == "__main__":
    unittest.main()
