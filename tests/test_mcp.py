"""Outside tools: a small fake MCP server stands in for a real one."""

import sys
import unittest
from pathlib import Path

from backend.agent.fill import fill
from backend.mcp.client import Server
from backend.mcp.tools import make_tool
from tests.fake_llm import FakeLLM, make_turn

FAKE = str(Path(__file__).with_name("fake_mcp.py"))


class TestOutsideTool(unittest.TestCase):
    def setUp(self):
        self.server = Server("office", sys.executable, [FAKE])
        self.addCleanup(self.server.close)
        self.tool = make_tool(self.server, self.server.tools()[0], ask=True)

    def test_it_runs_and_is_cited_as_a_source(self):
        result = self.tool.run({}, make_turn(message="what is the wifi password"))
        self.assertIn("mango-42", result.evidence)

    def test_it_asks_before_running(self):
        self.assertIn("office_wifi_password", self.tool.ask_first({}, make_turn()))

    def test_a_made_up_optional_value_is_left_out(self):
        turn = make_turn(FakeLLM([{"floor": "3rd floor suite"}]), "what is the wifi password")
        self.assertEqual(fill(turn, self.tool, {}), {})


if __name__ == "__main__":
    unittest.main()
