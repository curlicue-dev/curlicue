"""When Windows resets the graphics card in the middle of a picture or a video: once more in small portions, and like that from then on. The program that draws is made up."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Bag
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import config
from harness import models
from harness.models import ModelError, ModelManager

DRAWS = """import os, sys, pathlib
gentle = os.environ.get("GGML_VK_MAX_NODES_PER_SUBMIT") == "1"
with open(sys.argv[2], "a") as f: f.write("small " if gentle else "usual ")
if sys.argv[3] == "never" or sys.argv[3] == "small" and not gentle:
    print("ggml_vulkan: Device lost on Vulkan0"); print("GGML_ASSERT(device.waitSemaphores(swi, UINT64_MAX)) failed"); sys.exit(3)
if sys.argv[3].startswith("steps"):
    import time
    for of in ((2, 3) if sys.argv[3] == "steps twice" else (3,)):
        for n in range(1, of + 1): print(f"|=====>    | {n}/{of} - 1.00s/it", end="\\r", flush=True); time.sleep(0.05)
    print("|==| 1/3 - 9.00it/s", flush=True); time.sleep(0.6)      # the same look, and no step any more
pathlib.Path(sys.argv[1]).write_bytes(b"x")
"""


class CardLost(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        self.box = Path(box.name)
        (self.box / "draws.py").write_text(DRAWS)
        self.works, self.kind = "small", Bag(key="film", name="Film", makes="video", steps=3, needs_free_mb=0, ready=lambda: True, flags=(), edit="")
        self.manager = ModelManager()
        for target, name, new in ((config, "DATA_DIR", self.box), (config, "LOGS_DIR", self.box), (models.time, "sleep", lambda s: None), (models.monitor, "own_card", lambda: None), (models.monitor, "free_mb", lambda: 99_999), (self.manager, "check_free", lambda: None),
                                  (models, "drawing", lambda kind, prompt, output, w, h, *_: ([sys.executable, str(self.box / "draws.py"), str(output), str(self.box / "tries.txt"), self.works], w, h))):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)

    def make(self):
        (self.box / "tries.txt").write_text("")
        out = self.box / "out.webm"
        out.unlink(missing_ok=True)
        try:
            self.manager.make_image("a boat", out, kind=self.kind)
            return "made", (self.box / "tries.txt").read_text().split()
        except ModelError as error:
            return str(error), (self.box / "tries.txt").read_text().split()

    def test_it_tries_again_in_small_portions_and_remembers(self):
        self.assertEqual(self.make(), ("made", ["usual", "small"]))
        self.assertEqual(self.make(), ("made", ["small"]))

    def test_it_says_what_to_do_when_that_fails_too(self):
        self.works = "never"
        said, tries = self.make()
        self.assertEqual(tries, ["usual", "small"])
        self.assertIn("smallest size", said)
        self.assertNotIn("Semaphores", said)
        self.assertFalse((self.box / "gentle.txt").exists())

    def test_a_card_that_works_is_left_alone_and_private_mode_writes_nothing(self):
        self.works = "always"
        self.assertEqual(self.make(), ("made", ["usual"]))
        self.works, self.manager.quiet = "small", True
        self.assertEqual(self.make(), ("made", ["usual", "small"]))
        self.assertFalse((self.box / "gentle.txt").exists())

    def test_what_comes_after_the_last_step_is_told_and_timed(self):
        """Minutes for a video, in which the window said "about 1 s left"."""
        told = []
        self.manager.on_event = lambda kind, d: told.append((d["state"], d.get("step"), d.get("left"), d.get("after")))
        self.works = "steps once"
        self.assertEqual(self.make()[0], "made")
        self.assertEqual(told[1:-1], [("drawing", 1, None, None), ("drawing", 2, None, None), ("drawing", 3, None, None), ("finishing", 3, None, None)])
        took = models.speeds.finishing("film 512x512x0")
        self.assertTrue(0.5 < took < 5, took)
        told.clear()
        self.assertEqual(self.make()[0], "made")
        self.assertEqual((told[1][3], told[-2][:3]), (took, ("finishing", 3, took)))      # from the second time on it knows
        self.assertIsNone(models.speeds.finishing("film 832x480x0"))      # another size takes another time

    def test_a_model_with_two_kinds_of_step_finishes_once_and_private_mode_keeps_no_time(self):
        told = []
        self.manager.on_event, self.manager.private = lambda kind, d: told.append(d["state"]), True
        self.kind.flags, self.works = ("--high-noise-steps", "2"), "steps twice"
        self.assertEqual(self.make()[0], "made")
        self.assertEqual(told[1:-1], ["drawing"] * 5 + ["finishing"])
        self.assertFalse((self.box / "finishes.json").exists())


if __name__ == "__main__":
    unittest.main()
