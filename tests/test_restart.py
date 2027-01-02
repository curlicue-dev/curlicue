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


REAL_EDGE = main.open_edge


class Restart(unittest.TestCase):
    def setUp(self):
        box = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(box.cleanup)
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = free.getsockname()[1]
        self.windows, self.copies, self.looked, self.again = [], [], [], []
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
        for thing, name, value in ((main, "Harness", harness), (main, "open_edge", edge), (main, "open_window", lambda _address: None), (main, "RUNNING_FILE", home / "running.json"), (main, "TURN_FILE", home / "starting.lock"), (main.config, "GUI_PORT", port), (main.config, "PROBLEM", ""), (main, "GRACE", 1), (main.taskbar, "close", lambda *_: None),
                                   (main.maps, "tidy", lambda: None), (main, "start_again", lambda: self.again.append(1)), (main.taskbar, "mark_soon", lambda *_: None), (main.Updater, "install", lambda _: False), (main.sys, "argv", ["main.py"])):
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

    def test_clicked_twice_at_once_only_one_starts(self):
        """FOUND: the second looked too early, waited 40 seconds and then said that the port is in use."""
        begun = time.monotonic()
        for _ in range(3):
            self.start()
        self.assertTrue(until(lambda: len(self.windows) == 3), "the others bring up the window of the first")
        self.assertTrue(until(lambda: sum(t.is_alive() for t in self.threads) == 1))
        self.assertEqual(len(self.copies), 1)
        self.assertLess(time.monotonic() - begun, 20)

    def test_a_drive_without_room_is_named_and_not_the_port(self):
        import sqlite3
        for error, words in ((sqlite3.OperationalError("database or disk is full"), "drive is full"), (OSError(28, "No space left on device"), "drive is full")):
            with mock.patch.object(main, "Harness", side_effect=error), self.assertRaises(SystemExit) as end:
                main.main()
            self.assertIn(words, str(end.exception))
            self.assertNotIn("Port", str(end.exception))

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

    def test_planned_tasks_go_on_without_a_window(self):
        told = []
        with mock.patch.object(main.taskbar, "notify", lambda *words: told.append(words)):
            self.start()
            self.assertTrue(until(lambda: self.windows and self.looked))
            one = self.copies[0]
            one.store.set_settings({"background": True})
            one.centre.tasks.save({"name": "Plants", "prompt": "Water them", "when": {"kind": "every", "minutes": 60}})
            self.windows[0].shut = True
            self.assertTrue(until(lambda: told))
            self.assertFalse(one.centre.stopping)
            one.centre.tasks.tasks[0]["next"] = 5                # it is time
            self.assertTrue(until(lambda: ("Plants", "Water them") in told))
            self.assertTrue(main.already_running())              # opened again: a window comes, and no second copy
            self.assertEqual((len(self.windows), len(self.copies)), (2, 1))
            time.sleep(1.5)
            self.windows[1].shut = True
            self.assertTrue(until(lambda: len(told) == 3))
            one.store.set_settings({"background": False})        # switched off: it ends
            self.slow.set()
            self.threads[0].join(20)
            self.assertFalse(self.threads[0].is_alive())

    def test_a_copy_in_the_background_opens_again_as_the_new_version(self):
        told = []
        with mock.patch.object(main.taskbar, "notify", lambda *words: told.append(words)):
            self.start()
            self.assertTrue(until(lambda: self.windows and self.looked))
            one = self.copies[0]
            one.store.set_settings({"background": True})
            one.centre.tasks.save({"name": "Plants", "prompt": "Water them", "when": {"kind": "every", "minutes": 60}})
            self.windows[0].shut = True
            self.assertTrue(until(lambda: told))
            one.centre.updater.state["state"] = "ready"
            self.assertFalse(one.again.is_set())                 # it does not open a window that nobody asked for
            self.assertTrue(main.already_running())
            self.assertTrue(one.again.is_set())
            self.assertEqual(len(self.windows), 1)
            self.slow.set()
            self.threads[0].join(20)
            self.assertEqual((self.again, self.threads[0].is_alive()), ([1], False))

    def test_no_test_can_open_the_real_window(self):
        with mock.patch.object(main.subprocess, "Popen") as run, self.assertRaises(SystemExit):
            REAL_EDGE("http://127.0.0.1:1")
        run.assert_not_called()

    def test_the_window_has_no_developer_tools(self):
        with tempfile.TemporaryDirectory() as box:
            file = Path(box) / "Default" / "Preferences"
            main.calm_profile(Path(box))
            self.assertEqual(json.loads(file.read_text("utf-8")), {"devtools": {"availability": 2}})
            file.write_text(json.dumps({"a": "ü", "devtools": {"x": 1}}), "utf-8")
            main.calm_profile(Path(box))
            self.assertEqual(json.loads(file.read_text("utf-8")), {"a": "ü", "devtools": {"x": 1, "availability": 2}})
            file.write_text("broken", "utf-8")
            main.calm_profile(Path(box))
            self.assertEqual(file.read_text("utf-8"), "broken")


if __name__ == "__main__":
    unittest.main()
