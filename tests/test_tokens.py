"""Slips that cost real jobs a lot of time, and are now caught without a model."""
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness.engine import Engine
from harness.commands import luck, same_ids
from harness.planner import no_bodies

BODY = """class SnakeGame {
  constructor(width) {
    this.score = 0;
  }

  move() {
    if (this.isGameOver) {
      return;
    }
%s  }

  generateFood() {
    while (true) { this.x = 1; }
  }
}
function start() { ... }
""" % ("    this.score += 1;\n" * 60)


class Cheap(unittest.TestCase):
    def test_function_bodies_leave_the_interface(self):
        short = no_bodies(BODY)
        self.assertLess(len(short), 200)
        for kept in ("class SnakeGame", "this.score = 0;", "move() { ... }", "generateFood() { ... }", "function start() { ... }"):
            self.assertIn(kept, short)
        self.assertNotIn("+= 1", short)
        listing = "start(): begins a game\n" * 60
        self.assertEqual(no_bodies(listing), listing)
        self.assertEqual(no_bodies(BODY[:-60] + "function broken() {\n" + "x\n" * 400).count("{ ... }"), 1)      # what does not end stays as it is

    def test_ids_are_spelled_as_in_the_interface(self):
        page = "<div id='score'>0</div><div id='bestScore'>0</div>"
        self.assertEqual(same_ids("""document.getElementById('best-score'); click("#best_score"); 'best-score text'; click('#other')""", page),
                         """document.getElementById('bestScore'); click("#bestScore"); 'best-score text'; click('#other')""")
        both = page + "<p id='best-score'>"
        self.assertEqual(same_ids("click('#best-score')", both), "click('#best-score')")

    def test_old_chat_is_trimmed_seldom_but_deep(self):
        """Every trim makes the model read the whole conversation again, so after one there must be room for several turns."""
        engine = Engine.__new__(Engine)
        engine.stop, engine._checkpoint, engine._thinks = None, lambda job: None, lambda wanted: False
        engine.models = mock.Mock()
        engine.models.count_tokens = lambda messages, thinking=False: sum(len(m["content"]) for m in messages) // 4
        messages, trims = [{"role": "system", "content": "s" * 8000}, {"role": "user", "content": "u" * 16_000}], 0
        for turn in range(10, 30):
            before = [m["content"] for m in messages]
            messages = engine._fit({}, {}, "big", messages, False, "code")
            trims += [m["content"] for m in messages] != before
            self.assertTrue(messages)
            messages += [{"role": "assistant", "content": f"{turn}" * 300}, {"role": "user", "content": f"{turn}" * 900}]
        self.assertLessEqual(trims, 3)
        self.assertEqual(messages[1]["content"], "u" * 16_000)

    def test_random_functions_are_found(self):
        js = "class Game {\n  constructor() {\n    this.a = 1;\n  }\n  food() {\n    this.x = Math.random();\n  }\n}\n"
        self.assertEqual(luck({"rules.js": js, "game.js": "function start() {\n  game.food();\n}\nfunction stop() {\n}\n"}),
                         ["food in rules.js uses random values", "start in game.js calls food"])
        self.assertEqual(luck({"a.py": "import random\ndef roll():\n    return random.randint(1, 6)\ndef two():\n    return 2\n"}), ["roll in a.py uses random values"])
        self.assertEqual(luck({"a.js": "const f = () => 1;"}), [])


if __name__ == "__main__":
    unittest.main()
