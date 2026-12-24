import unittest

from backend.agent.context import live_info_hint
from backend.agent.prompts import HARNESS_CONTEXT, build_system_prompt


class TestHarnessContext(unittest.TestCase):
    def test_system_prompt_teaches_identity_and_shop_query(self):
        prompt = build_system_prompt()
        self.assertIn("Keshav", prompt)
        self.assertIn(HARNESS_CONTEXT.strip().split("\n")[0], prompt)
        self.assertIn("so who are you", prompt.lower())
        self.assertIn("laptop", prompt.lower())
        self.assertIn("what is laptop in", prompt.lower())

    def test_identity_hint_forbids_search(self):
        hint = live_info_hint("so who are you ?")
        self.assertIn("Keshav", hint)
        self.assertIn("web_search", hint.lower())
        self.assertIn("do not", hint.lower())

    def test_chat_hint_answers_knowledge_instead_of_refusing(self):
        hint = live_info_hint("explain gravity")
        self.assertIn("general knowledge", hint.lower())
        self.assertNotIn("no live knowledge", hint.lower())
        prompt = build_system_prompt()
        self.assertIn("tell me about india", prompt.lower())
        self.assertIn("never refuse", prompt.lower())
        self.assertNotIn("You have no live knowledge after training.", prompt)

    def test_shop_hint_uses_product_words_only(self):
        hint = live_info_hint("what is the cheapest laptop in flipkart ?")
        self.assertIn("'laptop'", hint)
        self.assertIn("full sentence", hint.lower())
