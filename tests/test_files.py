"""File tools: what they change, what they refuse, and how they read your words."""

import unittest

from backend import config
from backend.agent.fill import without_folder
from backend.tools.file_changes import edit_file, without_echo, write_file
from backend.tools.files import read_file
from backend.tools.paths import safe_path, typed_name
from tests.fake_llm import make_turn


class TestPaths(unittest.TestCase):
    def test_nothing_outside_the_working_folder(self):
        for name in ("../secret.txt", "C:/Windows/win.ini", ".env", ".git/config"):
            with self.assertRaises(ValueError):
                safe_path(name)

    def test_a_leading_slash_means_inside_the_folder(self):
        self.assertEqual(safe_path("/a.txt"), config.WORKSPACE / "a.txt")

    def test_the_folder_you_name_is_kept(self):
        self.assertEqual(typed_name("save it to delhi.txt in support/workspace"), "support/workspace/delhi.txt")


class TestEditing(unittest.TestCase):
    def setUp(self):
        write_file({"path": "shop.txt", "content": "milk, eggs"}, make_turn(message="make shop.txt"))

    def edit(self, **args):
        edit_file({"path": "shop.txt", "old": "", **args}, make_turn(message="change shop.txt"))
        return (config.WORKSPACE / "shop.txt").read_text()

    def test_add_replace_and_remove(self):
        self.assertEqual(self.edit(how="add", text="bread"), "milk, eggs\nbread\n")
        self.assertEqual(self.edit(how="replace", old="bread", text="rice"), "milk, eggs\nrice\n")
        self.assertEqual(self.edit(how="remove", old="rice", text=""), "milk, eggs\n")

    def test_old_text_repeated_by_the_model_is_not_added_again(self):
        self.assertEqual(without_echo("milk, eggs, bread", "milk, eggs\n"), "bread")
        self.assertEqual(without_echo("milk, eggs\nbread", "milk, eggs\n"), "bread")

    def test_the_folder_is_not_written_into_the_file(self):
        self.assertEqual(without_folder("call mom in support/workspace", "support/workspace/todo.txt"), "call mom")
        self.assertEqual(without_folder("tea in the cup", "todo.txt"), "tea in the cup")

    def test_reading_with_no_name_asks_which_file(self):
        result = read_file({"input": "show me what is in there"}, make_turn(message="show me what is in there"))
        self.assertEqual(result.reply, "Which file do you mean?")


if __name__ == "__main__":
    unittest.main()
