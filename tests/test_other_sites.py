"""When a site refuses the browser or gives nothing to read, other sites are tried before giving up."""

import unittest
from unittest.mock import patch

from backend.agent import loop
from backend.agent.other_sites import other_sites
from backend.tools.base import Result, Tool
from backend.tools.registry import TOOLS
from backend.web import blocked
from tests.fake_llm import FakeLLM, make_turn, pick

PLAYWRIGHT_ERROR = ("Page.goto: net::ERR_HTTP2_PROTOCOL_ERROR at https://www.zomato.com/search?q=food\n"
                    "Call log:\n  - navigating to \"https://www.zomato.com/search?q=food\"")
SHOP = next(tool for tool in TOOLS if tool.name == "shop_price")


def refuses(*_args, **_kwargs):
    raise Exception(PLAYWRIGHT_ERROR)


def search_tool(result):
    calls = []
    return Tool("web_search", "search", lambda args, turn: calls.append(args["input"]) or result), calls


def of_type(events, kind):
    return [event for event in events if event["type"] == kind]


class Fresh(unittest.TestCase):
    def setUp(self):
        blocked.blocked.clear()
        self.addCleanup(blocked.blocked.clear)


class TestOtherSites(Fresh):
    def chat(self, search, writes=("A thali costs about 90 rupees [1].",)):
        llm = FakeLLM([pick("shop_price")], list(writes))  # the model is asked once: a second question would fail
        with patch("backend.agent.gate.all_tools", return_value=[SHOP, search]), \
                patch("backend.agent.other_sites.all_tools", return_value=[SHOP, search]), \
                patch("backend.tools.shop.browser_open", side_effect=refuses):
            return list(loop.run(make_turn(llm, "what's cheapest food in zomato")))

    def test_another_site_is_used_without_asking_the_model(self):
        search, calls = search_tool(Result("Read menu.example", evidence="[1] Menu\nA thali costs 90 rupees."))
        events = self.chat(search)
        answer = of_type(events, "answer")[0]["text"]
        self.assertEqual(len(calls), 1)
        self.assertIn("90 rupees", answer)
        self.assertIn("zomato.com refuses automated browsers", answer)  # the person is told where it came from
        self.assertNotIn("Call log", answer)

    def test_when_other_sites_have_nothing_the_person_is_told_and_it_stops(self):
        search, calls = search_tool(Result("No results", ok=False))
        answer = of_type(self.chat(search), "answer")[0]["text"]
        self.assertEqual(len(calls), 1)
        self.assertEqual(answer, "zomato.com refuses automated browsers, so I can't read it.")

    def test_a_shop_page_with_no_prices_to_read_also_tries_other_sites(self):
        search, calls = search_tool(Result("Read menu.example", evidence="[1] Menu\nA thali costs 90 rupees."))
        llm = FakeLLM([pick("shop_price")], ["A thali costs about 90 rupees [1]."])
        with patch("backend.agent.gate.all_tools", return_value=[SHOP, search]), \
                patch("backend.agent.other_sites.all_tools", return_value=[SHOP, search]), \
                patch("backend.tools.shop.browser_open", return_value="Opened 'https://www.swiggy.com/'"), \
                patch("backend.tools.shop.browser_run", return_value=("Swiggy", "")):
            answer = of_type(list(loop.run(make_turn(llm, "cheapest pizza on swiggy"))), "answer")[0]["text"]
        self.assertEqual(len(calls), 1)
        self.assertIn("90 rupees", answer)

    def test_a_search_is_made_once_only(self):
        refused = Result("no", ok=False, try_elsewhere="a.example")
        turn = make_turn(message="look it up")
        with patch("backend.agent.other_sites.all_tools", return_value=[search_tool(Result("x"))[0]]):
            turn.steps = [("open_page", {}, refused)]
            self.assertEqual(other_sites(turn)[0].name, "web_search")
            turn.steps = [("web_search", {}, Result("found")), ("open_page", {}, refused)]
            self.assertIsNone(other_sites(turn))
            turn.steps = [("open_page", {}, Result("fine"))]
            self.assertIsNone(other_sites(turn))


if __name__ == "__main__":
    unittest.main()
