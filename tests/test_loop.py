"""The loop: tools run, risky steps wait for you, and it knows when to stop."""

import unittest
from unittest.mock import patch

from backend import config
from backend.agent import loop
from backend.agent.session import Session
from backend.tools.base import Result, Tool
from tests.fake_llm import FakeLLM, make_turn, pick


def run(events):
    return list(events)


def of_type(events, kind):
    return [event for event in events if event["type"] == kind]


class TestFiles(unittest.TestCase):
    def setUp(self):
        self.path = config.WORKSPACE / "loop.txt"
        self.path.unlink(missing_ok=True)

    def write(self, session, text):
        llm = FakeLLM([pick("write_file"), {"path": "loop.txt", "content": text}])
        return run(loop.run(make_turn(llm, f"create loop.txt with {text}", session)))

    def test_a_new_file_is_written_at_once(self):
        events = self.write(Session(path=None), "milk")
        self.assertEqual(self.path.read_text(), "milk\n")
        self.assertIn("Created `loop.txt`", of_type(events, "answer")[0]["text"])

    def test_replacing_a_file_waits_for_your_ok(self):
        session = Session(path=None)
        self.write(session, "old")
        events = self.write(session, "new")
        self.assertTrue(of_type(events, "approval_needed"))
        self.assertEqual(self.path.read_text(), "old\n")
        run(loop.resume(session, True))
        self.assertEqual(self.path.read_text(), "new\n")

    def test_saying_no_changes_nothing(self):
        session = Session(path=None)
        self.write(session, "old")
        self.write(session, "new")
        events = run(loop.resume(session, False))
        self.assertEqual(self.path.read_text(), "old\n")
        self.assertIn("did not do that", of_type(events, "answer")[0]["text"])


class TestStopping(unittest.TestCase):
    def test_a_bot_check_pauses_and_carries_on_after_you(self):
        results = [Result("blocked", blocked_url="https://shop.example/a"), Result("ok", reply="Read it.")]
        tool = Tool("web_search", "search", lambda args, turn: results.pop(0))
        session = Session(path=None)
        with patch("backend.agent.gate.all_tools", return_value=[tool]):
            first = run(loop.run(make_turn(FakeLLM([pick("web_search")]), "look it up", session)))
            self.assertEqual(of_type(first, "needs_you")[0]["url"], "https://shop.example/a")
            then = run(loop.resume(session, True))
        self.assertEqual(of_type(then, "answer")[0]["text"], "Read it.")

    def test_a_broken_tool_is_reported_not_raised(self):
        tool = Tool("web_search", "search", lambda args, turn: 1 / 0)
        llm = FakeLLM([pick("web_search"), pick("web_search")])
        with patch("backend.agent.gate.all_tools", return_value=[tool]):
            events = run(loop.run(make_turn(llm, "look it up")))
        self.assertIn("I could not do that", of_type(events, "answer")[0]["text"])


if __name__ == "__main__":
    unittest.main()
