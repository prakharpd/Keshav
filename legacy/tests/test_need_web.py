import unittest

from backend.agent.need_web import classify_need, is_identity_query


class TestNeedWeb(unittest.TestCase):
    def test_latest_news_browses(self):
        need = classify_need("what is the latest news")
        self.assertEqual(need.action, "browse")
        self.assertFalse(need.needs_images)

    def test_show_me_images(self):
        need = classify_need("show me the Eiffel Tower")
        self.assertEqual(need.action, "browse")
        self.assertTrue(need.needs_images)

    def test_picture_keyword(self):
        need = classify_need("picture of a red panda")
        self.assertEqual(need.action, "browse")
        self.assertTrue(need.needs_images)

    def test_explain_gravity_stays_chat(self):
        need = classify_need("explain gravity")
        self.assertEqual(need.action, "answer")
        self.assertFalse(need.needs_images)

    def test_write_poem_stays_chat(self):
        need = classify_need("write a short poem about rain")
        self.assertEqual(need.action, "answer")
        self.assertFalse(need.needs_images)

    def test_explain_latest_news_still_browses(self):
        need = classify_need("explain the latest news")
        self.assertEqual(need.action, "browse")

    def test_unsure_defaults_to_browse(self):
        need = classify_need("who is the prime minister of Japan")
        self.assertEqual(need.action, "browse")

    def test_empty_stays_chat(self):
        need = classify_need("   ")
        self.assertEqual(need.action, "answer")

    def test_math_stays_chat(self):
        need = classify_need("what is 2+2?")
        self.assertEqual(need.action, "answer")
        self.assertFalse(need.needs_images)

    def test_keyboard_mash_stays_chat(self):
        need = classify_need("asdfghjkl zxcvbnm")
        self.assertEqual(need.action, "answer")

    def test_hi_stays_chat(self):
        self.assertEqual(classify_need("Hi").action, "answer")
        self.assertEqual(classify_need("hello!").action, "answer")
        self.assertEqual(classify_need("thanks").action, "answer")

    def test_who_are_you_stays_chat(self):
        self.assertEqual(classify_need("who are you?").action, "answer")
        self.assertEqual(classify_need("who are you ?").action, "answer")
        self.assertEqual(classify_need("what can you do").action, "answer")
        self.assertEqual(classify_need("so who are you ?").action, "answer")
        self.assertEqual(classify_need("ok, who are you").action, "answer")
        self.assertTrue(is_identity_query("so who are you?"))
        self.assertFalse(is_identity_query("who is the prime minister of Japan"))

    def test_tell_me_about_tokyo_stays_chat(self):
        need = classify_need("tell me about tokyo")
        self.assertEqual(need.action, "answer")
        self.assertFalse(need.needs_images)

    def test_tell_me_about_latest_news_still_browses(self):
        self.assertEqual(classify_need("tell me about the latest news").action, "browse")

    def test_zomato_query_browses(self):
        self.assertEqual(classify_need("cheapest pizza on zomato").action, "browse")

    def test_misspelled_temperature_browses(self):
        self.assertEqual(
            classify_need("what is the tempeerature in new delhi").action, "browse"
        )


if __name__ == "__main__":
    unittest.main()
