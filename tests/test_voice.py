"""Reading replies out loud: what is spoken, and what happens when voice is not installed."""

import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from backend.flask_app import routes_voice
from backend.flask_app.app import app
from backend.voice_mode.text_cleaning import clean_for_speech, split_sentences
from backend.voice_mode.voice_config import MAX_CHARS
from tests import TEMP


class TestSpokenText(unittest.TestCase):
    def test_marks_links_and_pictures_are_not_read_out(self):
        reply = ("## Weather\n**Delhi** is `17°C`. See [Open-Meteo](https://open-meteo.com) or https://a.example/x\n"
                 "- clear sky 🌤\n![a cat](/downloads/cat.jpg)\n```\nprint(1)\n```")
        spoken = clean_for_speech(reply)
        for mark in ("*", "#", "`", "http", "cat.jpg", "print", "🌤"):
            self.assertNotIn(mark, spoken)
        for word in ("Weather", "Delhi is 17°C", "Open-Meteo", "clear sky"):
            self.assertIn(word, spoken)

    def test_a_long_reply_stops_at_the_end_of_a_sentence(self):
        spoken = clean_for_speech("This is one sentence. " * 200)
        self.assertLess(len(spoken), MAX_CHARS + 40)
        self.assertTrue(spoken.endswith("sentence. That's the short version."))

    def test_nothing_is_lost_when_it_is_split(self):
        text = "Hello there. " * 100
        parts = split_sentences(text)
        self.assertGreater(len(parts), 1)
        self.assertEqual(" ".join(parts), text.strip())


class TestRoutes(unittest.TestCase):
    def speak(self, **body):
        return app.test_client().post("/speak", json=body)

    def test_a_reply_becomes_a_sound_file(self):
        sound = Path(TEMP) / "a.wav"
        sound.write_bytes(b"RIFF....WAVE")
        tool = MagicMock(DEFAULT_SPEED=1.0, DEFAULT_VOICE="af_heart")
        tool.speak_to_file.return_value = str(sound)
        with patch.object(routes_voice, "voice_tool", tool), patch.object(routes_voice, "VOICE_ENABLED", True):
            with self.speak(text="hello", speed="not a number") as reply:
                self.assertEqual((reply.status_code, reply.mimetype), (200, "audio/wav"))
            self.assertEqual(self.speak(text="  ").status_code, 400)
        tool.speak_to_file.assert_called_once_with("hello", voice="af_heart", speed=1.0)

    def test_without_the_voice_package_the_app_still_answers(self):
        with patch.object(routes_voice, "VOICE_ENABLED", False):
            self.assertFalse(app.test_client().get("/voice/status").get_json()["available"])
            self.assertEqual(self.speak(text="hello").status_code, 503)


if __name__ == "__main__":
    unittest.main()
