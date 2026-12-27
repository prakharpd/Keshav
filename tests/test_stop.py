"""Stop ends the wait at once, whether the app is waiting for a model or a tool."""

import threading
import time
import unittest
from unittest.mock import patch

from backend.agent import assistant
from backend.agent.session import Session
from backend.agent.stopping import StoppableModel, Stopped, wait_for
from tests.fake_llm import FakeLLM, make_turn

SLOW = 5  # seconds. Nothing here should ever take this long


def after(seconds, action):
    threading.Timer(seconds, action).start()


class SlowLLM(FakeLLM):
    def choose(self, messages, schema, max_tokens=300):
        time.sleep(SLOW)
        return {}

    def write(self, messages, max_tokens=0):
        time.sleep(SLOW)
        return "too late"

    def stream(self, messages, max_tokens=0):
        yield "Once upon "
        time.sleep(SLOW)
        yield "a time"


class TestWaiting(unittest.TestCase):
    def test_the_result_and_errors_come_through(self):
        self.assertEqual(wait_for(threading.Event(), lambda: 7), 7)
        with self.assertRaises(ZeroDivisionError):
            wait_for(threading.Event(), lambda: 1 / 0)

    def test_stop_ends_a_long_wait_at_once(self):
        stop, start = threading.Event(), time.time()
        after(0.2, stop.set)
        with self.assertRaises(Stopped):
            wait_for(stop, lambda: time.sleep(SLOW))
        self.assertLess(time.time() - start, 1)

    def test_nothing_new_starts_after_stop(self):
        stop, ran = threading.Event(), []
        stop.set()
        with self.assertRaises(Stopped):
            wait_for(stop, lambda: ran.append(1))
        self.assertEqual(ran, [])

    def test_the_part_of_an_answer_already_shown_is_kept(self):
        turn = make_turn(SlowLLM())
        after(0.2, turn.stop.set)
        self.assertEqual(list(StoppableModel(turn.llm, turn).stream([])), ["Once upon "])


class TestStopButton(unittest.TestCase):
    def setUp(self):
        for change in (patch.object(assistant, "session", Session(path=None)),
                       patch.object(assistant, "get_llm", return_value=SlowLLM())):
            change.start()
            self.addCleanup(change.stop)

    def events_with_stop(self, message):
        start = time.time()
        events = assistant.handle(message)
        after(0.3, assistant.stop)
        found = list(events)
        self.assertLess(time.time() - start, 2)
        return found

    def test_stop_while_the_model_is_thinking(self):
        found = self.events_with_stop("what is the price of gold today")
        self.assertEqual([(e["type"], e.get("text")) for e in found[-2:]], [("answer", "Stopped."), ("done", None)])

    def test_stop_while_a_tool_is_working(self):
        with patch("backend.tools.web_search.search", lambda *a, **k: time.sleep(SLOW)), \
                patch("backend.agent.loop.obvious_choice") as choice:
            choice.side_effect = lambda _turn, tools: (next(t for t in tools if t.name == "web_search"),
                                                       {"input": "gold price"})
            found = self.events_with_stop("what is the price of gold today")
        self.assertIn("tool_call", [event["type"] for event in found])
        self.assertEqual(found[-2]["text"], "Stopped.")

    def test_the_next_message_has_its_own_stop_flag(self):
        self.events_with_stop("what is the price of gold today")
        left_behind = assistant.stop_flag
        list(assistant.handle("thanks"))
        self.assertTrue(left_behind.is_set())
        self.assertFalse(assistant.stop_flag.is_set())


if __name__ == "__main__":
    unittest.main()
