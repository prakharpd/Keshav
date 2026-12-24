"""Memory between messages, and the slash commands."""

import unittest
from pathlib import Path

from backend.agent import assistant, commands
from backend.agent.session import Session
from tests import TEMP


class TestSession(unittest.TestCase):
    def test_the_chat_survives_a_restart(self):
        path = Path(TEMP) / "chat.json"
        Session(path).add("hi", "hello")
        self.assertEqual(Session(path).turns[0]["user"], "hi")

    def test_history_is_short_and_keeps_the_list_that_was_shown(self):
        session = Session(path=None)
        session.add("news", "word " * 300 + "\n**Sources**\n- [1] x", [("Story", "https://a.example")], shown=True)
        said = session.history(1)[1]["content"]
        self.assertLess(len(said), 500)
        self.assertIn("(Listed: 1. Story <https://a.example>)", said)
        self.assertEqual(session.listed(), [["Story", "https://a.example"]])


class TestCommands(unittest.TestCase):
    def run_command(self, text, session):
        return [event.get("text", "") for event in commands.run(text, session)]

    def test_undo_puts_a_changed_file_back(self):
        from backend import config

        path = config.WORKSPACE / "undo.txt"
        path.write_text("new", encoding="utf-8")
        session = Session(path=None)
        session.add("change it", "done", undo=[("undo.txt", "old")])
        self.assertIn("Put back: undo.txt", self.run_command("/undo", session)[0])
        self.assertEqual(path.read_text(encoding="utf-8"), "old")

    def test_a_dropped_approval_still_leaves_the_file_in_the_chat(self):
        session, before = Session(path=None), assistant.session
        turn = type("Turn", (), {"message": "replace a.txt"})()
        tool = type("Tool", (), {"name": "write_file"})()
        session.paused = {"turn": turn, "tool": tool, "args": {"path": "a.txt"}}
        assistant.session = session
        try:
            assistant.forget_paused()
        finally:
            assistant.session = before
        self.assertEqual((session.files(), session.paused), (["a.txt"], None))


if __name__ == "__main__":
    unittest.main()
