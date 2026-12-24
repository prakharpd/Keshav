import unittest

from backend.agent.router import route
from backend.llm.base import LLMError
from tests.fake_llm import ScriptedLLM, job, make_turn, plan

TODAY = "Tuesday, 22 December 2026"
CRICKET = [
    {"role": "user", "content": "who won the last cricket world cup"},
    {"role": "assistant", "content": "England won."},
]


def first(llm, message, history=None, today=None, mode=""):
    return route(make_turn(llm, message, history, today), mode)[0]


class TestOneJob(unittest.TestCase):
    def test_greeting_skips_the_model(self):
        llm = ScriptedLLM([])
        self.assertEqual(first(llm, "hi").mode, "chat")
        self.assertEqual(llm.prompts, [])

    def test_url_goes_to_lookup(self):
        picked = first(ScriptedLLM([]), "summarize https://example.com/a")
        self.assertEqual((picked.mode, picked.url), ("lookup", "https://example.com/a"))

    def test_model_choice_is_used(self):
        picked = first(ScriptedLLM([plan(job("weather", "Pune"))]), "weather in pune")
        self.assertEqual((picked.mode, picked.query), ("weather", "Pune"))

    def test_news_never_answered_from_memory(self):
        self.assertEqual(first(ScriptedLLM([plan(job("chat"))]), "latest news about spacex").mode, "lookup")

    def test_research_words_force_research(self):
        picked = first(ScriptedLLM([plan(job("chat"))]), "do a deep research on solid state batteries")
        self.assertEqual(picked.mode, "research")

    def test_images_need_picture_words(self):
        self.assertEqual(first(ScriptedLLM([plan(job("images", "screen", 1))]), "take a screenshot").mode, "agent")

    def test_shop_needs_a_named_store(self):
        llm = ScriptedLLM([plan(job("shop", "macbook air", store="flipkart"))])
        self.assertEqual(first(llm, "how much is a macbook air").mode, "lookup")

    def test_weather_needs_weather_words(self):
        llm = ScriptedLLM([plan(job("weather", "india"))])
        self.assertEqual(first(llm, "latest iphone price in india").mode, "lookup")

    def test_weather_in_a_place_always_uses_weather(self):
        picked = first(ScriptedLLM([plan(job("lookup", "weather london"))]), "weather in london")
        self.assertEqual((picked.mode, picked.query), ("weather", "london"))

    def test_rain_on_a_match_is_not_weather_by_place(self):
        self.assertNotEqual(first(ScriptedLLM([plan(job("chat"))]), "will it rain on my cricket match").mode, "weather")

    def test_file_jobs_go_to_the_agent(self):
        self.assertEqual(first(ScriptedLLM([plan(job("chat"))]), "list the files in my workspace").mode, "agent")

    def test_forced_mode_from_ui(self):
        self.assertEqual(first(ScriptedLLM([plan(job("chat"))]), "electric cars", mode="research").mode, "research")

    def test_unreachable_model_stops_the_turn(self):
        class Dead(ScriptedLLM):
            def _complete(self, *a, **k):
                raise LLMError("Ollama error 402: add credits")

        with self.assertRaises(LLMError):
            route(make_turn(Dead([]), "latest news about spacex"))

    def test_model_failure_falls_back_to_rules(self):
        llm = ScriptedLLM(["nonsense", "nonsense"])
        self.assertIn(first(llm, "latest news about spacex").mode, ("lookup", "chat"))


class TestSearchWords(unittest.TestCase):
    def test_copied_example_query_is_replaced(self):
        picked = first(ScriptedLLM([plan(job("images", "red panda", 1))]), "show me a picture of a lighthouse")
        self.assertIn("lighthouse", picked.query)

    def test_latest_questions_get_this_year(self):
        llm = ScriptedLLM([plan(job("lookup", "latest iPhone price in India"))])
        self.assertIn("2026", first(llm, "latest iphone price in india", today=TODAY).query)

    def test_last_something_does_not_get_a_year(self):
        llm = ScriptedLLM([plan(job("lookup", "last cricket world cup winner"))])
        self.assertNotIn("2026", first(llm, "who won the last cricket world cup", today=TODAY).query)

    def test_explicit_year_is_not_doubled(self):
        llm = ScriptedLLM([plan(job("lookup", "2023 cricket world cup winner"))])
        self.assertNotIn("2026", first(llm, "who won the 2023 cricket world cup", today=TODAY).query)

    def test_follow_up_without_topic_gets_the_old_topic(self):
        llm = ScriptedLLM([plan(job("lookup", "winning captain age"))])
        self.assertIn("cricket", first(llm, "how old is the winning captain", CRICKET).query)

    def test_resolved_follow_up_is_left_alone(self):
        llm = ScriptedLLM([plan(job("lookup", "Eoin Morgan cricket captain age"))])
        self.assertEqual(first(llm, "how old is their captain", CRICKET).query, "Eoin Morgan cricket captain age")


if __name__ == "__main__":
    unittest.main()
