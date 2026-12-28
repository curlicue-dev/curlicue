"""Temporary folders that stayed behind."""
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import config
from harness import sandbox


class Tidy(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.home = Path(holder.name)
        for name in ("page-1", "used", "empty"):
            (self.home / name / "Default").mkdir(parents=True)
        (self.home / "page-1" / "Default" / "History").write_text("x")
        (self.home / "note.txt").write_text("not ours")

    def test_only_old_ones_that_nobody_uses(self):
        with mock.patch.object(config, "SANDBOX_DIR", self.home), open(self.home / "used" / "lock", "w"):
            sandbox.tidy()
            self.assertEqual({p.name for p in self.home.iterdir()}, {"page-1", "used", "empty", "note.txt"}, "they are new")
            sandbox.tidy(-1)
            self.assertEqual({p.name for p in self.home.iterdir()}, {"used", "note.txt"})
        with mock.patch.object(config, "SANDBOX_DIR", self.home / "nowhere"):
            sandbox.tidy()

    def test_it_waits_for_a_file_that_is_still_held(self):
        file = open(self.home / "page-1" / "Default" / "held", "w")
        threading.Timer(0.6, file.close).start()
        self.assertFalse(sandbox.away(self.home / "page-1", 0.1))
        self.assertTrue(sandbox.away(self.home / "page-1", 5))
        start = time.monotonic()
        self.assertTrue(sandbox.away(self.home / "nowhere"))
        self.assertLess(time.monotonic() - start, 1)


if __name__ == "__main__":
    unittest.main()
