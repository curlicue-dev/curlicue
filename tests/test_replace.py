"""Correcting one test inside a test file."""
import unittest

from tests.helpers import config                             # noqa: F401
from harness.testing import allow_await, replace_test, test_blocks, tidy_names

JS = """// load: a.js
const START = 3;

test("adds, once", () => {
  assertEqual(add(1, 2), 3);
});

test('waits', async () => {
  await wait(1);
});

test("last", () => assert(true));
"""
PY = """import unittest


class T(unittest.TestCase):
    def test_a(self):
        self.assertEqual(1, 1)

    def test_b(self):
        self.assertEqual(2, 3)

    def test_c(self):
        pass


if __name__ == "__main__":
    unittest.main()
"""
test_blocks.__test__ = False


class Replacing(unittest.TestCase):
    def test_names(self):
        self.assertEqual(list(test_blocks(JS)), ["adds, once", "waits", "last"])
        self.assertEqual(list(test_blocks(PY)), ["test_a", "test_b", "test_c"])

    def test_javascript(self):
        new = replace_test(JS, "waits", "```js\ntest('waits', () => {\n  assert(1);\n});\n```")
        self.assertIn("test('waits', () => {\n  assert(1);\n});\n\ntest(\"last\"", new)
        self.assertIn("const START = 3;", new)
        self.assertEqual(list(test_blocks(replace_test(JS, "waits", ""))), ["adds, once", "last"])

    def test_python(self):
        for text in ("def test_b(self):\n    self.assertEqual(2, 2)", "    def test_b(self):\n        self.assertEqual(2, 2)\n"):
            new = replace_test(PY, "test_b", text)
            compile(new, "t", "exec")
            self.assertIn("    def test_b(self):\n        self.assertEqual(2, 2)\n\n    def test_c", new)
        new = replace_test(PY, "test_c", "")
        compile(new, "t", "exec")
        self.assertIn('if __name__ == "__main__":', new)

    def test_patches_stay_with_their_test(self):
        code = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        pass\n\n    @patch('x', 1)\n    @patch('sys.stdout')\n    def test_b(self, out):\n        pass\n\n    def test_c(self):\n        pass\n"
        new = replace_test(code, "test_a", "def test_a(self):\n    x = 1")
        self.assertIn("        x = 1\n\n    @patch('x', 1)\n    @patch('sys.stdout')\n    def test_b", new)
        self.assertIn("    @patch('sys.stdout')\n    def test_b(self, out):\n        y = 2", replace_test(code, "test_b", "def test_b(self, out):\n    y = 2"))
        self.assertNotIn("@patch", replace_test(code, "test_b", "def test_b(self):\n    y = 2"))
        self.assertIn("    @patch('z')\n    def test_b", replace_test(code, "test_b", "@patch('z')\ndef test_b(self, out):\n    y = 2"))

    def test_names_of_the_page_are_repaired(self):
        page = "Elements: #score. Globals in game.js: game is the current SnakeGame(20, 3). running is true while a game is played. start(): makes a new game. tick(): calls game.update(), then draw()."
        rules = "class SnakeGame. update() runs one step. move(dx, dy) moves. over starts false."
        code = 'game.start(); game.tick(); game.update(); assertEqual(game.running, game.over); document.getElementById("#score"); window.start; start(); a.b.start();'
        self.assertEqual(tidy_names(code, page, rules), 'start(); tick(); game.update(); assertEqual(running, game.over); document.getElementById("score"); window.start; start(); a.b.start();')
        self.assertEqual(tidy_names("game.start();", page, rules + " start() begins."), "game.start();")      # the class has it too

    def test_methods_of_a_class_stay_methods(self):
        rules = "rules.js defines class SnakeGame(width, height). step(): makes one move. move(dx, dy): turns."
        self.assertEqual(tidy_names("game.step(); game.move(0, 1);", rules), "game.step(); game.move(0, 1);")

    def test_await_always_works(self):
        fixed = allow_await(JS)
        self.assertEqual(fixed.count("async () =>"), 3)
        self.assertEqual(allow_await(fixed), fixed)
        self.assertIn("async function", allow_await("test('a', function () {"))

    def test_unsafe_changes_are_refused(self):
        self.assertIsNone(replace_test(JS, "nothing", "test('x', f)"))
        self.assertIsNone(replace_test(JS, "waits", "I think the test is fine."))
        self.assertIsNone(replace_test(JS, "waits", "test('a', f);\ntest('b', f);"))
        two = replace_test(JS, "waits", "")
        self.assertIsNone(replace_test(two, "last", ""))


if __name__ == "__main__":
    unittest.main()
