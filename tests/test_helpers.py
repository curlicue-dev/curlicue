"""A helper that has no room on the card slows its model down. It stays out then, and comes back if it was not the helper."""
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

import config
from harness import helpers, monitor, speeds
from harness.helpers import Watch

FLAGS = ("-ngl", "all", "--spec-type", "ngram-mod,draft-mtp", "--spec-draft-model", "h.gguf", "--spec-draft-n-max", "3", "-ub", "256")
MODEL = config.Model("helped", "Helped", Path("m.gguf"), 32768, FLAGS)


class Helpers(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.dict(config.MODELS, {"helped": MODEL}), mock.patch.object(monitor, "own_card", lambda: 16000), mock.patch.object(speeds, "writing", lambda key: {"now": 200})):
            p.start()
            self.addCleanup(p.stop)
        self.watch = Watch()

    def test_it_stays_out_after_two_slow_answers(self):
        self.assertEqual(self.watch.flags(MODEL), FLAGS)
        self.assertEqual(self.watch.note(MODEL, 900, 56), "")
        self.assertIn("without its helper", self.watch.note(MODEL, 900, 57))
        self.assertTrue(self.watch.off("helped"))
        self.assertEqual(self.watch.flags(MODEL), ("-ngl", "all", "-ub", "256", "--spec-type", "ngram-mod"))      # what needs no room stays
        self.assertEqual(self.watch.note(MODEL, 900, 139), "")
        self.assertTrue(self.watch.off("helped"), "it was the helper")
        self.assertEqual(self.watch.note(MODEL, 900, 30), "", "and it does not go to and fro")
        self.assertTrue(self.watch.off("helped"))
        self.watch.forget("helped")
        self.assertEqual(self.watch.flags(MODEL), FLAGS)

    def test_it_comes_back_if_it_was_not_the_helper(self):
        self.watch.note(MODEL, 900, 56), self.watch.note(MODEL, 900, 57)
        self.assertIn("gets it back", self.watch.note(MODEL, 900, 50))
        self.assertEqual((self.watch.off("helped"), self.watch.flags(MODEL)), (False, FLAGS))
        self.assertEqual([self.watch.note(MODEL, 900, 20) for _ in range(4)], [""] * 4)

    def test_what_says_nothing(self):
        for model, tokens, speed in ((MODEL, 50, 20), (MODEL, 900, 120), (replace(MODEL, context=4096), 900, 20), (MODEL, 900, 0)):
            self.assertEqual([self.watch.note(model, tokens, speed) for _ in range(3)], [""] * 3, (tokens, speed))
        self.watch.note(MODEL, 900, 56), self.watch.note(MODEL, 900, 150), self.watch.note(MODEL, 900, 56)      # one slow answer now and then
        self.assertFalse(self.watch.off("helped"))
        with mock.patch.object(monitor, "own_card", lambda: 0):
            self.assertEqual([self.watch.note(MODEL, 900, 20) for _ in range(3)], [""] * 3)


if __name__ == "__main__":
    unittest.main()
