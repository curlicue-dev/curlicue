"""Closing the app and opening it again at once. The window is made up, everything else is the real start."""
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import tests.helpers                                        # noqa: F401  (sets the import path)
import main


class Window:
    """Stands for Edge. shut: its process has ended."""
    def __init__(self, address):
        self.address, self.shut, self.pid = address, False, 0

    def poll(self):
        return 0 if self.shut else None

    def wait(self, _=None):
        return 0

    def terminate(self):
        self.shut = True


def until(true, seconds=15):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if true():
            return True
        time.sleep(0.02)
    return False


class Restart(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        self.windows, self.copies, self.looked = [], [], []
        self.slow = threading.Event()                            # set: the last sync is done
        real, home = main.Harness, Path(box.name)

        def harness():
            one = real(home / f"{len(self.copies)}.db", port)
            one.centre.sync.last_call = lambda: self.slow.wait(10)
            one.centre.sync.watch = one.centre.shop.watch = lambda *_: None
            one.centre.updater.watch = lambda _wanted: self.looked.append(one)
            self.copies.append(one)
            return one

        def edge(address):
            self.windows.append(Window(address))
            return self.windows[-1]
        for thing, name, value in ((main, "Harness", harness), (main, "open_edge", edge), (main, "RUNNING_FILE", home / "running.json"), (main.config, "GUI_PORT", port), (main.config, "PROBLEM", ""), (main, "GRACE", 1), (main.taskbar, "close", lambda _: None),
                                   (main.maps, "tidy", lambda: None), (main.taskbar, "mark_soon", lambda *_: None), (main.Updater, "install", lambda _: False), (main.sys, "argv", ["main.py"])):
            patch = mock.patch.object(thing, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.threads = []
        self.addCleanup(self.end)

    def end(self):
        self.slow.set()
        for one in self.copies:
            one.store.listeners.clear()
        for window in self.windows:
            window.shut = True
        for thread in self.threads:
            thread.join(20)

    def start(self):
        self.threads.append(threading.Thread(target=main.main, daemon=True))
        self.threads[-1].start()

    def test_opened_again_while_it_still_closes(self):
        self.start()
        self.assertTrue(until(lambda: self.windows and self.looked))
        self.windows[0].shut = True
        self.assertTrue(until(lambda: self.copies[0].centre.stopping))
        self.start()                                             # the first one is still sending the last chats
        time.sleep(1)
        self.assertEqual(len(self.windows), 1, "the copy that closes must not open a window")
        self.slow.set()
        self.assertTrue(until(lambda: len(self.looked) == 2), "the new copy starts, and looks for new versions")
        self.assertTrue(until(lambda: len(self.windows) == 2))
        self.threads[0].join(20)
        note = json.loads(main.RUNNING_FILE.read_text("utf-8"))
        self.assertEqual(note["token"], self.copies[1].centre.token)      # the old copy left the note of the new one alone
        self.assertTrue(main.already_running())

    def test_opened_twice_it_stays_open(self):
        """Edge hands the second window over to the process that is there already, and its own process ends at once."""
        self.start()
        self.assertTrue(until(lambda: self.windows))
        page = self.copies[0].store.listen()
        self.assertTrue(main.already_running())
        self.windows[1].shut = True
        time.sleep(3)
        self.assertFalse(self.copies[0].centre.stopping)
        self.windows[0].shut = True
        self.copies[0].store.forget(page)                        # now the page is closed too
        self.slow.set()
        self.threads[0].join(20)
        self.assertFalse(self.threads[0].is_alive())


if __name__ == "__main__":
    unittest.main()
