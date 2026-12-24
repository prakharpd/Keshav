import unittest
from unittest.mock import patch

from backend.agent.react import ReactRun
from backend.agent.react_prompts import cut_made_up_results
from tests.fake_llm import ScriptedLLM, make_turn


class TestToolLoop(unittest.TestCase):
    def test_cut_removes_made_up_results(self):
        raw = 'Thought: x\nAction: ls_list\nAction Input: {"path": "."}\nObservation: fake\nFinal Answer: lie'
        cut = cut_made_up_results(raw)
        self.assertNotIn("Final Answer", cut)
        self.assertIn("ls_list", cut)

    def test_cut_keeps_plain_final_answer(self):
        raw = "Thought: done\nFinal Answer: hello"
        self.assertEqual(cut_made_up_results(raw), raw)

    @patch("backend.agent.react.dispatch", return_value="file a.txt")
    @patch("backend.agent.react.browser_frame", return_value=None)
    def test_runs_tool_then_answers(self, _frame, dispatch):
        llm = ScriptedLLM(
            [
                'Thought: look\nAction: ls_list\nAction Input: {"path": "."}',
                "Thought: ok\nFinal Answer: There is a.txt",
            ]
        )
        events = list(ReactRun(make_turn(llm, "list files")).run())
        kinds = [e["type"] for e in events]
        self.assertIn("tool_call", kinds)
        self.assertEqual([e for e in events if e["type"] == "answer"][0]["text"], "There is a.txt")
        dispatch.assert_called_once()

    def test_answer_before_any_tool_is_refused(self):
        llm = ScriptedLLM(["Final Answer: I made a file"] * 3)
        events = list(ReactRun(make_turn(llm, "make a file")).run())
        text = [e for e in events if e["type"] == "answer"][0]["text"]
        self.assertIn("could not", text.lower())
        self.assertNotIn("I made a file", text)

    @patch("backend.agent.react.dispatch", return_value="same result")
    @patch("backend.agent.react.browser_frame", return_value=None)
    def test_loop_guard_stops_repeated_calls(self, _frame, dispatch):
        same = 'Thought: again\nAction: ls_list\nAction Input: {"path": "."}'
        llm = ScriptedLLM([same, same, same, "Based on the listing, there is nothing new."])
        events = list(ReactRun(make_turn(llm, "list files")).run())
        self.assertEqual(dispatch.call_count, 1)
        self.assertTrue(any(e["type"] == "answer" for e in events))

    @patch("backend.agent.react_handlers.needs_approval", return_value="deletes files")
    def test_dangerous_call_waits_for_approval(self, _needs):
        llm = ScriptedLLM(['Thought: x\nAction: execute_bash\nAction Input: {"command": "del *"}'])
        run = ReactRun(make_turn(llm, "delete everything"))
        events = list(run.run())
        self.assertEqual(events[-2]["type"], "approval_needed")
        self.assertIsNotNone(run.pending)

    @patch("backend.agent.react_handlers.needs_approval", return_value="deletes files")
    def test_declined_approval_runs_nothing(self, _needs):
        llm = ScriptedLLM(['Thought: x\nAction: execute_bash\nAction Input: {"command": "del *"}'])
        run = ReactRun(make_turn(llm, "delete everything"))
        list(run.run())
        with patch("backend.agent.react.dispatch") as dispatch:
            events = list(run.resume(False))
        dispatch.assert_not_called()
        self.assertIn("did not run", [e for e in events if e["type"] == "answer"][0]["text"])


if __name__ == "__main__":
    unittest.main()
