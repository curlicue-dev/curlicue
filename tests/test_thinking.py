"""When is a thinking model done? No model needed."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness.thinking import enough

DRAFT = "The head starts at 5.\n\n    *   `expected`: 8\n    *   `wrong`: \"test\"\n    *   `reason`: 5 + 3 is 8.\n"
CALM = "    *   Move 1: the head is at 6, as the interface says.\n" * 10


class Enough(unittest.TestCase):
    def setUp(self):
        self.done = enough("judge_test")

    def test_an_answer_and_calm_after_it_is_enough(self):
        self.assertTrue(self.done(DRAFT + CALM))
        self.assertTrue(self.done('**wrong**: code\n' + CALM))

    def test_no_answer_yet(self):
        self.assertFalse(self.done("The test may be wrong: test it.\n" + CALM * 3))
        self.assertFalse(self.done(DRAFT))                       # it is still writing the other fields

    def test_doubt_gives_more_time(self):
        self.assertFalse(self.done(DRAFT + CALM + "Wait, does the tail move first?\n" + CALM[:200]))
        self.assertTrue(self.done(DRAFT + "Wait, does the tail move first? Yes.\n" + CALM))

    def test_a_changed_mind_may_use_the_whole_budget(self):
        self.assertFalse(self.done(DRAFT + "`wrong`: \"code\"\n" + CALM * 3))

    def test_other_roles_are_left_alone(self):
        self.assertIsNone(enough("code"))
        self.assertIsNone(enough("plan"))


if __name__ == "__main__":
    unittest.main()
