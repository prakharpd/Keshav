"""Several steps on one website: click, go back, ask about the page we ended on."""

import unittest

from backend.agent import loop
from backend.agent.seen import after_a_step
from backend.tools.base import Result
from backend.tools.page_reading import focus
from tests.fake_browser import browser_with
from tests.fake_llm import FakeLLM, make_turn, pick

WIKI = "https://wiki.example"
PAGES = {
    f"{WIKI}/enigma": {"title": "Enigma machine", "text": "Enigma was broken in the county of Nowhere.",
                       "links": {"Bletchley Park": f"{WIKI}/park", "Send a letter": f"{WIKI}/sent"}},
    f"{WIKI}/park": {"title": "Bletchley Park", "text": "Bletchley Park is in Buckinghamshire.",
                     "links": {"Milton Keynes": f"{WIKI}/keynes"}},
    f"{WIKI}/keynes": {"title": "Milton Keynes", "text": "Milton Keynes is a city."},
    f"{WIKI}/sent": {"title": "Sent", "text": "The letter is on its way."},
}


class TestSteps(unittest.TestCase):
    def setUp(self):
        self.page, inside = browser_with(PAGES, f"{WIKI}/enigma")
        self.addCleanup(inside.close)

    def say(self, message, choices=()):
        self.llm = FakeLLM(choices, ["Fine [1]."])
        self.turn = make_turn(self.llm, message)
        return list(loop.run(self.turn))

    def test_click_then_answer_from_the_new_page(self):
        self.say("click on Bletchley Park and tell me which county it is in")
        self.assertEqual(self.page.url, f"{WIKI}/park")
        asked = self.llm.seen[-1][-1]["content"]
        self.assertIn("Buckinghamshire", asked)
        self.assertIn("About Bletchley Park: tell me which county it is in", asked)

    def test_a_second_click_works_on_the_page_we_moved_to(self):
        self.say("click on Bletchley Park")
        self.say("click on Milton Keynes")
        self.assertEqual(self.page.url, f"{WIKI}/keynes")

    def test_go_back(self):
        self.say("click on Bletchley Park")
        self.say("go back")
        self.assertEqual(self.page.url, f"{WIKI}/enigma")

    def test_a_click_that_sends_something_waits_for_your_ok(self):
        events = self.say("click on Send a letter")
        self.assertEqual([event["type"] for event in events], ["approval_needed"])
        self.assertEqual(self.page.url, f"{WIKI}/enigma")

    def test_a_question_about_the_open_page(self):
        self.say("what does this page say about Enigma?")
        self.assertIn("county of Nowhere", self.llm.seen[-1][-1]["content"])

    def test_nothing_with_that_name_is_said_plainly(self):
        self.page.url = f"{WIKI}/sent"  # a page without links
        events = self.say("click on Bletchley Park", [pick("reply")])  # after a failure the model may try something else
        self.assertIn("I found nothing to click", events[-1]["text"])


class TestWhatTheModelSees(unittest.TestCase):
    def setUp(self):
        _page, inside = browser_with(PAGES, f"{WIKI}/enigma")
        self.addCleanup(inside.close)

    def turn_of(self, tier, message="open it"):
        turn = make_turn(FakeLLM(tier=tier), message)
        turn.steps = [("open_page", {}, Result("Opened", evidence="old page text"))]
        return turn

    def test_bigger_models_see_more_between_steps(self):
        self.assertEqual(after_a_step(self.turn_of("small")), "")
        self.assertIn("old page text", after_a_step(self.turn_of("medium")))
        self.assertNotIn("link “Bletchley Park”", after_a_step(self.turn_of("medium")))
        self.assertIn("link “Bletchley Park”", after_a_step(self.turn_of("large")))

    def test_only_a_small_model_forgets_the_pages_on_the_way(self):
        for tier, left in (("small", ""), ("large", "old page text")):
            turn = self.turn_of(tier, "open the wiki, click on Bletchley Park and tell me where it is")
            focus(turn, "Bletchley Park")
            self.assertEqual(turn.steps[0][2].evidence, left)


if __name__ == "__main__":
    unittest.main()
