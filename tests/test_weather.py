import unittest

from backend.web.weather import format_weather


class TestWeather(unittest.TestCase):
    def test_format_weather(self):
        data = {
            "where": "Pune, Maharashtra, India",
            "now": {"temperature_2m": 25.6, "apparent_temperature": 23.9, "relative_humidity_2m": 27, "weather_code": 3, "wind_speed_10m": 3.6},
            "days": {
                "time": ["2026-12-22", "2026-12-23"],
                "temperature_2m_max": [31.0, 32.0],
                "temperature_2m_min": [17.0, 18.0],
                "precipitation_probability_max": [0, 10],
                "weather_code": [3, 1],
            },
        }
        text = format_weather(data)
        self.assertIn("26°C", text)
        self.assertIn("overcast", text)
        self.assertIn("Open-Meteo", text)


if __name__ == "__main__":
    unittest.main()
