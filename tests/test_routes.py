"""The web addresses the chat page calls: messages, approvals, model switching, reset."""

import json
import re
import unittest
from unittest.mock import patch

import requests

from backend import config
from backend.agent import assistant
from backend.agent.session import Session
from backend.flask_app import routes_chat
from backend.flask_app.app import app
from backend.flask_app.ollama_models import is_pulled
from backend.llm import LLMError, state
from tests.fake_llm import FakeLLM, pick


class Web(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.use(patch.object(assistant, "session", Session(path=None)))
        self.use(patch.dict(state.current, {"provider": "ollama", "model": ""}))
        self.use(patch.dict(state.api_keys, {}, clear=True))

    def use(self, change):
        change.start()
        self.addCleanup(change.stop)

    def model(self, *choices, writes=()):
        self.use(patch.object(assistant, "get_llm", return_value=FakeLLM(choices, writes)))

    def events(self, path="/chat/stream", **body):
        text = self.client.post(path, json=body).get_data(as_text=True)
        return [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]


class TestPage(Web):
    def test_the_page_and_every_script_on_it_load(self):
        page = self.client.get("/").get_data(as_text=True)
        files = re.findall(r'(?:src|href)="(/static/[^"]+)"', page)
        self.assertGreater(len(files), 15)
        for name in files:
            with self.client.get(name) as reply:
                self.assertEqual(reply.status_code, 200, name)


class TestChat(Web):
    def test_an_answer_comes_as_events_and_ends_with_done(self):
        self.model(writes=["Hi there!"])
        events = self.events(message="hello")
        self.assertEqual((events[-2]["text"], events[-1]["type"]), ("Hi there!", "done"))

    def test_nothing_or_nonsense_is_refused(self):
        self.assertEqual(self.client.post("/chat/stream", json={"message": "  "}).status_code, 400)
        self.assertEqual(self.client.post("/chat/stream", data="not json").status_code, 400)

    def test_a_second_message_at_the_same_time_is_told_to_wait(self):
        with routes_chat.turn_lock:
            self.assertEqual(self.events(message="hi")[0]["text"], routes_chat.BUSY)

    def test_a_model_problem_is_shown_and_the_next_message_works(self):
        with patch.object(assistant, "get_llm", side_effect=LLMError("Cannot reach ollama. Is it running?")):
            self.assertEqual(self.events(message="hello")[0], {"type": "error", "text": "Cannot reach ollama. Is it running?"})
        self.model(writes=["Back again."])
        self.assertEqual(self.events(message="hello")[-2]["text"], "Back again.")

    def test_approving_a_step_does_it(self):
        path = config.WORKSPACE / "route.txt"
        path.write_text("old\n", encoding="utf-8")
        self.model(pick("write_file"), {"path": "route.txt", "content": "new"})
        self.assertEqual(self.events(message="create route.txt with new")[0]["type"], "approval_needed")
        self.assertEqual(path.read_text(encoding="utf-8"), "old\n")
        self.events("/chat/resume", approved=True)
        self.assertEqual(path.read_text(encoding="utf-8"), "new\n")

    def test_approving_when_nothing_waits(self):
        self.assertIn("Nothing is waiting", self.events("/chat/resume", approved=True)[0]["text"])

    def test_reset_forgets_the_chat(self):
        assistant.session.add("hi", "hello")
        with patch.object(routes_chat, "browser_close"), patch.object(routes_chat, "clear_voice_cache"):
            self.assertEqual(self.client.post("/reset").status_code, 200)
        self.assertEqual(assistant.session.turns, [])


class TestModels(Web):
    def setUp(self):
        super().setUp()
        self.use(patch("backend.flask_app.routes_models.pulled_model_names", return_value=["llama3:latest", "qwen3:1.7b"]))

    def switch(self, **choice):
        reply = self.client.post("/provider", json=choice)
        return reply.status_code, reply.get_data(as_text=True)

    def test_switching_and_what_is_refused(self):
        self.assertEqual(self.switch(provider="ollama", model="llama3")[0], 200)
        for choice, why in (({"provider": "ollama", "model": "nope:1b"}, "not pulled"), ({"provider": "openai"}, "API key"),
                            ({"provider": "magic"}, "Unknown provider"), ({"provider": "lmstudio"}, "Type a model name")):
            code, text = self.switch(**choice)
            self.assertEqual((code, why in text), (400, True), choice)

    def test_a_pasted_key_is_never_sent_back(self):
        code, text = self.switch(provider="openai", api_key="sk-secret")
        listed = self.client.get("/models").get_data(as_text=True) + self.client.get("/status").get_data(as_text=True)
        self.assertEqual((code, "sk-secret" in text + listed), (200, False))

    def test_the_short_name_of_a_model_is_enough(self):
        self.assertTrue(is_pulled("llama3", ["llama3:latest"]))
        self.assertFalse(is_pulled("llama3", ["llama3:8b"]))

    def test_ollama_that_is_off_is_reported(self):
        with patch("backend.flask_app.routes_models.requests.get", side_effect=requests.ConnectionError("refused")):
            self.assertFalse(self.client.get("/status").get_json()["connected"])


if __name__ == "__main__":
    unittest.main()
