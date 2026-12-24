import unittest

from backend.agent.react_tools import parse_react, parsed_to_step


class TestParseReact(unittest.TestCase):
    def test_text_open_page(self):
        text = (
            "Thought: I need today's news.\n"
            "Action: open_page\n"
            'Action Input: {"url": "https://news.google.com"}'
        )
        parsed = parse_react(text)
        self.assertEqual(parsed["action"], "open_page")
        self.assertEqual(parsed["action_input"]["url"], "https://news.google.com")
        self.assertFalse(parsed["final_answer"])

        step = parsed_to_step(parsed, raw_text=text)
        self.assertEqual(step["kind"], "tool")
        self.assertEqual(step["name"], "open_page")
        self.assertEqual(step["args"]["url"], "https://news.google.com")

    def test_final_answer(self):
        text = "Thought: I have enough.\nFinal Answer: Top story is a storm warning."
        parsed = parse_react(text)
        self.assertEqual(parsed["final_answer"], "Top story is a storm warning.")
        step = parsed_to_step(parsed, raw_text=text)
        self.assertEqual(step["kind"], "final")
        self.assertEqual(step["text"], "Top story is a storm warning.")

    def test_json_envelope(self):
        text = (
            '{"thought": "need a snapshot", "action": "snapshot_page", '
            '"action_input": {}}'
        )
        parsed = parse_react(text)
        self.assertEqual(parsed["action"], "snapshot_page")
        step = parsed_to_step(parsed)
        self.assertEqual(step["kind"], "tool")
        self.assertEqual(step["name"], "snapshot_page")
        self.assertEqual(step["args"], {})

    def test_bare_url_action_input(self):
        text = "Action: open_page\nAction Input: https://www.bing.com"
        parsed = parse_react(text)
        self.assertEqual(parsed["action_input"]["url"], "https://www.bing.com")

    def test_messy_url_extracts_http(self):
        text = (
            "Action: open_page\n"
            'Action Input: {"url": "https://www.bing.com/images/search?q=Eiffel+Tower"}\n'
            'Action Input: {"url": "https://www.bing.com/images/search?q=Eiffel+Tower"}'
        )
        parsed = parse_react(text)
        self.assertIn("bing.com/images", parsed["action_input"]["url"])
        self.assertTrue(parsed["action_input"]["url"].startswith("http"))

    def test_no_think_junk_dropped(self):
        text = (
            "Thought: nah\n"
            "Action: open_page\n"
            'Action Input: {"url": "/no_think"}'
        )
        parsed = parse_react(text)
        step = parsed_to_step(parsed, raw_text=text)
        self.assertNotEqual(step.get("kind"), "tool")

    def test_unknown_tool_not_called(self):
        text = "Action: explode_os\nAction Input: {}"
        parsed = parse_react(text)
        step = parsed_to_step(parsed, raw_text=text)
        self.assertNotEqual(step.get("kind"), "tool")

    def test_shell_command_from_plain_string(self):
        text = "Action: execute_bash\nAction Input: dir"
        parsed = parse_react(text)
        self.assertEqual(parsed["action"], "execute_bash")
        self.assertEqual(parsed["action_input"]["command"], "dir")


if __name__ == "__main__":
    unittest.main()
