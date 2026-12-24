import unittest
from unittest.mock import patch

from backend.agent.agent_core import DesktopAgent, _user_facing_reply
from backend.agent.weather_reply import (
    format_weather_reply,
    is_weather_query,
    parse_weather_json,
    reading_from_page,
    weather_location,
    weather_page_url,
)


class TestWeatherIntent(unittest.TestCase):
    def test_misspelled_temperature_is_weather(self):
        self.assertTrue(is_weather_query("what is the tempeerature in new delhi"))
        self.assertEqual(weather_location("what is the tempeerature in new delhi").lower(), "new delhi")

    def test_weather_in_city(self):
        self.assertTrue(is_weather_query("weather in tokyo"))
        self.assertEqual(weather_location("weather in tokyo").lower(), "tokyo")

    def test_canonical_page_url(self):
        self.assertTrue(weather_page_url("New Delhi").startswith("https://wttr.in/"))
        self.assertIn("New", weather_page_url("New Delhi"))


class TestWeatherParse(unittest.TestCase):
    def test_json_reading(self):
        payload = {
            "current_condition": [
                {
                    "temp_C": "22",
                    "FeelsLikeC": "21",
                    "humidity": "48",
                    "weatherDesc": [{"value": "Haze"}],
                }
            ],
            "nearest_area": [
                {
                    "areaName": [{"value": "New Delhi"}],
                    "region": [{"value": "Delhi"}],
                    "country": [{"value": "India"}],
                }
            ],
        }
        reading = parse_weather_json(payload, "new delhi")
        self.assertEqual(reading["temp_c"], "22")
        text = format_weather_reply(reading)
        self.assertIn("22°C", text)
        self.assertIn("New Delhi", text)
        self.assertNotIn("zhihu", text.lower())

    def test_page_fallback_needs_celsius(self):
        page = "New Delhi\n     \\   /     Haze\n      .-.      19 °C"
        reading = reading_from_page(page, "new delhi")
        self.assertEqual(reading["temp_c"], "19")
        self.assertIsNone(reading_from_page("zhihu gemini 17.8", "new delhi"))


class TestWeatherRecipe(unittest.TestCase):
    @patch("backend.agent.recipes.iter_weather_lookup")
    @patch("backend.agent.recipes.iter_shop_search")
    @patch("backend.agent.recipes.iter_image_fetch")
    def test_desktop_agent_short_circuits_weather(self, image_fetch, shop_fetch, weather_fetch):
        weather_fetch.return_value = iter(
            [{"type": "answer", "text": "New Delhi — 22°C"}, {"type": "done"}]
        )
        events = list(DesktopAgent().run("what is the tempeerature in new delhi"))
        weather_fetch.assert_called_once()
        shop_fetch.assert_not_called()
        image_fetch.assert_not_called()
        self.assertEqual(events[0]["type"], "answer")
        self.assertIn("22°C", events[0]["text"])

    @patch("backend.agent.weather_reply.finish_answer", side_effect=lambda text: text)
    @patch("backend.agent.weather_reply.dispatch")
    @patch("backend.agent.weather_reply.fetch_weather")
    def test_reply_uses_fetched_temp_not_page_chrome(self, fetch, dispatch, _finish):
        fetch.return_value = {
            "place": "New Delhi, Delhi",
            "temp_c": "22",
            "feels_c": "21",
            "desc": "Haze",
            "humidity": "48",
        }
        dispatch.return_value = "Opened wttr.in"
        from backend.agent.weather_reply import iter_weather_lookup

        events = list(iter_weather_lookup("what is the tempeerature in new delhi"))
        answers = [event["text"] for event in events if event.get("type") == "answer"]
        self.assertTrue(answers)
        self.assertIn("22°C", answers[0])
        self.assertNotIn("zhihu", answers[0].lower())
        dispatch.assert_called()
        self.assertEqual(dispatch.call_args[0][0], "open_page")


class TestOfftopicExcerpt(unittest.TestCase):
    def test_zhihu_dump_is_not_used_for_delhi_weather(self):
        zhihu = (
            "Latest from the page:\n"
            "- https://www.zhihu.com › question\n"
            "- 如何看待谷歌使用 AI 发布 17.8 亿行 Lean 代码的证明"
        )
        text = _user_facing_reply(
            "It is 4 degrees.",
            [("read_page", zhihu)],
            user_message="what is the tempeerature in new delhi",
        )
        self.assertNotIn("zhihu", text.lower())
        self.assertNotIn("谷歌", text)
        self.assertNotIn("4 degrees", text)
