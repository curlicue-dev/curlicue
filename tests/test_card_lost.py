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


if __name__ == "__main__":
    unittest.main()
