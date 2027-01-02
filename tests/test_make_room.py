"""Closing apps so that a model fits: what may be closed, and that only that is closed."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import config
from harness import make_room, models, monitor
from harness.files import CommandError
from harness.models import LowMemory, ModelError, ModelManager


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
        with mock.patch.object(make_room, "_groups", lambda kind: {"small.exe": [(1, 20)], "chrome.exe": [(2, 900), (3, 700)], "game.exe": [(4, 3000)]}):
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

    def test_vram_is_counted_by_what_an_app_holds_on_the_card(self):
        app = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        try:
            inside = lambda: ({os.getpid()}, set())
            card = mock.Mock(each=lambda: [(f"pid_{app.pid}_luid_0x1_phys_0", 700 * 2**20), (f"pid_{app.pid}_luid_0x2_phys_0", 100 * 2**20)])
            with mock.patch.object(monitor, "_by_program", card), mock.patch.object(make_room, "ours", lambda rows: inside()):
                sizes = {pid: mb for pids in make_room._groups("VRAM").values() for pid, mb in pids}
            self.assertEqual(sizes[app.pid], 800)
        finally:
            app.kill()
            app.wait()
        with mock.patch.object(monitor, "own_card", lambda: 16000), mock.patch.object(monitor, "_card_used", lambda: 15000):
            self.assertEqual(monitor.free_of("VRAM"), 1000)


class Opening(unittest.TestCase):
    """What opening a model does when memory gets short. The model program is a few lines of Python."""

    def open(self, says, free, card=0, quiet=True, healthy=False):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        box, self.starts, readings = Path(folder.name), 0, iter(free)
        file = box / "model.gguf"
        file.write_bytes(b"x" * 100)
        model = mock.Mock(path=file, program=None, context=1000, flags=(), mmproj=None, environment={}, needs_free_mb=8000)
        model.name = "Big one"
        manager, last = ModelManager(), [free[0]]
        manager.catalogue, manager.quiet, manager.check_free, manager._wait_for_memory = {"big": model}, quiet, lambda: None, lambda *_: None
        real = models.Job

        class Job(real):
            def popen(job, command, **more):
                self.starts += 1
                return super().popen([sys.executable, "-c", says], **more)

        def look():
            last[0] = next(readings, last[0])
            return last[0]

        self.addCleanup(manager.unload)
        manager._healthy = lambda: healthy and last[0] == free[-1]
        with mock.patch("harness.models.Job", Job), mock.patch.object(monitor, "free_mb", look), mock.patch.object(monitor, "own_card", lambda: card), \
                mock.patch.object(monitor, "gpu_mb", lambda: 0), mock.patch.object(config, "LOGS_DIR", box), mock.patch.object(config, "CHATS_DIR", box):
            manager.load("big")
        return manager

    def test_closing_waits_for_what_the_model_took_and_no_longer(self):
        for before, used in ((3000, [3900, 3900, 3350, 3000]), (1000, [9000, 8000, 7600, 7400, 1000]), (3000, [3050, 3050])):
            manager = self.open("import time; time.sleep(30)", [9000, 9000, 900], healthy=True)
            manager.card, read, began = before, [], time.monotonic()
            with mock.patch.object(monitor, "gpu_mb", lambda: read.append(used[min(len(read), len(used) - 1)]) or read[-1]):
                manager.unload()
            self.assertLess(time.monotonic() - began, 5)
            self.assertEqual(read[-1], {3900: 3350, 9000: 7400, 3050: 3050}[used[0]], "a small one, a big one, and one that took nothing")

    def test_a_short_dip_does_not_stop_it(self):
        self.assertEqual(self.open("import time; time.sleep(30)", [9000, 9000, 250, 250, 900], healthy=True).key, "big")
        self.assertEqual(self.starts, 1)

    def test_running_dry_says_what_it_really_takes(self):
        with self.assertRaises(LowMemory) as failed:
            self.open("import time; time.sleep(30)", [9000, 9000, 9000, 100])
        self.assertEqual((failed.exception.kind, failed.exception.name, self.starts), ("RAM", "Big one", 1))
        self.assertGreater(failed.exception.needs, 9000)

    def test_a_second_try_when_the_first_made_room(self):
        self.assertEqual(self.open("import time; time.sleep(30)", [9000, 9000, 9000, 100, 11000], healthy=True).key, "big")
        self.assertEqual(self.starts, 2)

    def test_a_full_graphics_card_is_told_apart(self):
        full = "print('ggml_vulkan: Device memory allocation of size 9 failed. vk::Device::allocateMemory: ErrorOutOfDeviceMemory'); raise SystemExit(1)"
        for quiet in (True, False):
            with self.assertRaises(LowMemory) as failed:
                self.open(full, [20000], card=16000, quiet=quiet)
            self.assertEqual(failed.exception.kind, "VRAM")
        with self.assertRaises(ModelError) as failed:            # any other trouble stays what it is
            self.open("print('error: unknown argument'); raise SystemExit(1)", [20000], card=16000)
        self.assertNotIsInstance(failed.exception, LowMemory)
