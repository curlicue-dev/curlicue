"""Closing apps so that a model fits: what may be closed, and that only that is closed."""
import os
import subprocess
import sys
import unittest
from unittest import mock

from harness import make_room, monitor
from harness.files import CommandError
from harness.models import LowMemory, ModelManager


class MakeRoom(unittest.TestCase):
    def test_curlicue_and_what_started_it_are_never_offered(self):
        rows = [(4, 0, "System"), (10, 4, "explorer.exe"), (20, 10, "editor.exe"), (30, 20, "pythonw.exe"), (31, 30, "pythonw.exe"), (40, 31, "msedge.exe"), (41, 40, "msedge.exe"),
                (50, 10, "msedge.exe"), (60, 10, "pythonw.exe")]
        mine, starters = make_room.ours(rows, 31)
        self.assertEqual(mine, {30, 31, 40, 41})                 # its own window, but not the browser that the user has open
        self.assertEqual(starters, {20, 10, 4})
        self.assertNotIn(os.getpid(), [pid for pids in make_room._groups().values() for pid, _ in pids])
        self.assertNotIn("explorer.exe", make_room._groups())

    def test_the_biggest_come_first_and_small_ones_are_left_out(self):
        with mock.patch.object(make_room, "_groups", lambda: {"small.exe": [(1, 20)], "chrome.exe": [(2, 900), (3, 700)], "game.exe": [(4, 3000)]}):
            self.assertEqual(make_room.apps(), [{"key": "game.exe", "name": "Game", "mb": 3000}, {"key": "chrome.exe", "name": "Chrome", "mb": 1600}])

    def test_only_what_was_picked_is_closed(self):
        picked, other = (subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"]) for _ in range(2))
        try:
            groups = lambda: {name: [(p.pid, 500)] for name, p in (("picked.exe", picked), ("other.exe", other)) if p.poll() is None}
            with mock.patch.object(make_room, "_groups", groups):
                self.assertEqual(make_room.close(["PICKED.exe", "explorer.exe"])["left"], [])      # a name that was never offered does nothing
            self.assertIsNotNone(picked.wait(5))
            self.assertIsNone(other.poll())
            with self.assertRaises(CommandError):
                make_room.close([])
        finally:
            for p in (picked, other):
                p.kill()
                p.wait()

    def test_no_long_wait_when_nothing_comes_back(self):
        now = [0.0]
        with mock.patch.object(monitor, "free_mb", lambda: 1000), mock.patch("harness.models.time.monotonic", lambda: now[0]), mock.patch("harness.models.time.sleep", lambda s: now.__setitem__(0, now[0] + s)):
            with self.assertRaises(LowMemory) as failed:
                ModelManager()._wait_for_memory(8000, "Big one")
        self.assertEqual((failed.exception.name, failed.exception.needs), ("Big one", 8000))
        self.assertLess(now[0], 10)
