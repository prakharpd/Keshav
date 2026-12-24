"""Runs the page script tests in tests/js together with the others. They need Node.js."""

import shutil
import subprocess
import unittest
from pathlib import Path

NODE = shutil.which("node")
FILES = sorted(Path(__file__).with_name("js").glob("*.test.js"))


@unittest.skipUnless(NODE, "Node.js is not installed")
class TestPageScripts(unittest.TestCase):
    def test_microphone_and_answers_in_the_chat(self):
        done = subprocess.run([NODE, "--test", *map(str, FILES)], capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
